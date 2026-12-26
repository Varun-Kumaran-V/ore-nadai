"""Loop 1 real-time citizen voice WebSocket endpoint (RQ-01..RQ-11)."""

import asyncio
import base64
import binascii
import contextlib
import time
from typing import Any

import httpx
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from google.genai import errors as genai_errors
from pydantic import ValidationError

from app.compiler.registry import ServicePackRegistry
from app.core.fsm import ConversationFSM, ExtractedTurnData
from app.core.language import detect_language
from app.core.policy_guard import PolicyGuard
from app.core.safety_lexicon import unchecked_note
from app.core.support_talk import waiting_for
from app.core.telemetry import TelemetryLedger, TurnTelemetry, calculate_turn_cost
from app.models.protocol import ClientEvent, InspectorEvent, ServerEvent, WSEventType
from app.models.session import CitizenSession, FSMState
from app.services.gemini_client import live_client
from app.services.llm_router import LLMCallMetadata, LLMRouter
from app.services.scheme_research import SchemeResearch
from app.services.speech_gateway import SpeechGateway, TTSResult
from app.services.status_photo import StatusPhotoReader

router = APIRouter()

# The web search starts early in the call. This is the most a caller waits for it at the end.
NEWS_WAIT_SECONDS = 4.0
PHOTO_TYPES = ("image/jpeg", "image/png", "image/webp")


class Loop1Runtime:
    """Cohesive dependency bundle for Loop 1 real-time citizen sessions."""

    def __init__(
        self,
        *,
        registry: ServicePackRegistry | None = None,
        fsm: ConversationFSM | None = None,
        policy_guard: PolicyGuard | None = None,
        speech_gateway: SpeechGateway | None = None,
        llm_router: LLMRouter | None = None,
        telemetry: TelemetryLedger | None = None,
        research: SchemeResearch | None = None,
        photo_reader: StatusPhotoReader | None = None,
    ) -> None:
        self.registry = registry or ServicePackRegistry()
        self.fsm = fsm or ConversationFSM()
        self.policy_guard = policy_guard or PolicyGuard()
        self.speech_gateway = speech_gateway or SpeechGateway()
        self.llm_router = llm_router or LLMRouter()
        self.telemetry = telemetry or TelemetryLedger()
        self.research = research or SchemeResearch(live_client(60_000))
        self.photo_reader = photo_reader or StatusPhotoReader(live_client(25_000))
        self.active_tts_tasks: dict[str, asyncio.Task[TTSResult]] = {}

    async def cancel_active_tts(self, session_id: str) -> bool:
        """Cancel and await any running TTS task for `session_id`."""
        was_flagged = self.speech_gateway.cancel_tts(session_id)
        task = self.active_tts_tasks.pop(session_id, None)
        if task is not None and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task
            return True
        return was_flagged


def get_runtime(websocket_or_app: Any) -> Loop1Runtime:
    """Retrieve or lazily initialize `Loop1Runtime` on FastAPI `app.state`."""
    app_obj = getattr(websocket_or_app, "app", websocket_or_app)
    runtime: Loop1Runtime | None = getattr(app_obj.state, "loop1_runtime", None)
    if runtime is None:
        runtime = Loop1Runtime()
        app_obj.state.loop1_runtime = runtime
    return runtime


def _combined_hotwords(runtime: Loop1Runtime, active_pack_id: str | None) -> list[str]:
    packs = runtime.registry.get_live_pack_map()
    if active_pack_id and active_pack_id in packs:
        return packs[active_pack_id].hotwords[:50]
    merged: list[str] = []
    for pack in packs.values():
        merged.extend(pack.hotwords)
    return list(dict.fromkeys(merged))[:50]


async def _read_photo(
    runtime: Loop1Runtime, session: CitizenSession, payload: dict[str, Any]
) -> dict[str, Any]:
    """Return the status in a photo. The photo itself is not kept."""
    case = session.support_case
    scheme = case.scheme if case is not None and not case.done else None
    mime_type = str(payload.get("mime_type", ""))
    reading = None
    if mime_type in PHOTO_TYPES:
        # A photo we cannot read gets the same reply as a blurred one: ask for it again.
        with contextlib.suppress(binascii.Error, ValidationError, genai_errors.APIError, httpx.HTTPError):
            photo = base64.b64decode(str(payload.get("image_base64", "")), validate=True)
            reading = await runtime.photo_reader.read(photo, mime_type, scheme)
    return reading.model_dump() if reading is not None else {"readable": False}


async def _run_turn_pipeline(
    websocket: WebSocket,
    runtime: Loop1Runtime,
    session: CitizenSession,
    *,
    utterance: str,
    event_type: str,
    asr_confidence: float = 1.0,
    stt_ms: float = 0.0,
    stt_audio_sec: float = 0.0,
    tts_enabled: bool = True,
    update_slots: dict[str, Any] | None = None,
    pre_redacted_fields: list[str] | None = None,
    photo: dict[str, Any] | None = None,
) -> None:
    """Execute PolicyGuard -> LLMRouter -> FSM -> BoundaryGuard -> TTS -> Telemetry."""
    t_turn_start = time.perf_counter()
    live_packs = runtime.registry.get_live_pack_map()
    expected_slot = waiting_for(session.support_case)
    guard_res = runtime.policy_guard.inspect_input(
        utterance, asked_for_number=expected_slot == "record_number"
    )
    if pre_redacted_fields:
        guard_res.redacted_fields = list(
            dict.fromkeys([*pre_redacted_fields, *guard_res.redacted_fields])
        )

    if session.active_pack_id and session.active_pack_id in live_packs:
        missing = runtime.fsm.missing_mandatory_slots(session, live_packs[session.active_pack_id])
        if missing:
            expected_slot = missing[0]

    llm_meta_extract = LLMCallMetadata()
    if event_type == "update_slot":
        extraction = ExtractedTurnData(intent="update_slot", is_correction=True)
    elif guard_res.escalate:
        extraction = ExtractedTurnData(intent="escalate")
    elif photo is not None:
        extraction = ExtractedTurnData(
            intent="support_stopped", extracted_slots={"photo": photo}
        )
    elif not guard_res.sanitized_text.strip():
        extraction = ExtractedTurnData()  # Nothing was heard, so there is nothing to read.
    else:
        extraction, llm_meta_extract = await runtime.llm_router.extract_intent_and_slots(
            guard_res.sanitized_text,
            language=session.language,
            active_pack_id=session.active_pack_id,
            expected_slot=expected_slot,
            available_packs=live_packs,
        )
        guard_res = runtime.policy_guard.apply_model_concern(guard_res, extraction.safety_concern)

    if session.support_case is not None and not session.support_case.done:
        wait = NEWS_WAIT_SECONDS if expected_slot == "confirm" else 0.0
        session.support_case.news = await runtime.research.results(session.support_case, wait)

    t_fsm_start = time.perf_counter()
    fsm_res = runtime.fsm.process_turn(
        session,
        guard_res.sanitized_text,
        extraction=extraction,
        asr_confidence=asr_confidence,
        available_packs=live_packs,
        guard_result=guard_res,
        event_type=event_type,
        update_slots=update_slots,
    )
    fsm_ms = round((time.perf_counter() - t_fsm_start) * 1000.0, 2)
    if session.support_case is not None and not session.support_case.done:
        runtime.research.start(session.support_case)

    if fsm_res.demand_job_query:
        runtime.registry.enqueue_demand(
            query=guard_res.sanitized_text,
            session_id=session.session_id,
            language=session.language,
            detected_topic=str(fsm_res.prompt_spec.get("topic", "uncompiled_scheme")),
        )

    # Every reply is fixed text in the caller's language, so the model cannot change a fact in it.
    out_guard = runtime.policy_guard.enforce_output_boundary(
        str(fsm_res.prompt_spec.get("fallback_text", ""))
    )
    final_text = out_guard.sanitized_text
    safety_unchecked = llm_meta_extract.error is not None and not guard_res.escalate
    if safety_unchecked:
        final_text = f"{final_text} {unchecked_note(session.language)}"

    llm_ms = llm_meta_extract.llm_ms
    in_tokens = llm_meta_extract.input_tokens
    out_tokens = llm_meta_extract.output_tokens

    tts_ms = 0.0
    tts_chars = 0
    cache_hit = False
    tts_audio_b64: str | None = None
    if tts_enabled and final_text:
        await runtime.cancel_active_tts(session.session_id)
        tts_task = asyncio.create_task(
            runtime.speech_gateway.synthesize(
                final_text,
                language=session.language,
                low_literacy_mode=session.low_literacy_mode,
                session_id=session.session_id,
                use_cache=True,
            )
        )
        runtime.active_tts_tasks[session.session_id] = tts_task
        try:
            tts_res = await tts_task
            tts_ms = tts_res.tts_ms
            tts_chars = tts_res.char_count
            cache_hit = tts_res.cache_hit
            if not tts_res.cancelled and tts_res.audio_bytes:
                tts_audio_b64 = base64.b64encode(tts_res.audio_bytes).decode("ascii")
        except asyncio.CancelledError:
            tts_chars = len(final_text)
        finally:
            if runtime.active_tts_tasks.get(session.session_id) is tts_task:
                runtime.active_tts_tasks.pop(session.session_id, None)

    total_ms = round((time.perf_counter() - t_turn_start) * 1000.0 + stt_ms, 2)
    cost_inr, cost_usd = calculate_turn_cost(
        stt_audio_sec=stt_audio_sec,
        llm_input_tokens=in_tokens,
        llm_output_tokens=out_tokens,
        tts_chars=tts_chars,
        cache_hit=cache_hit,
    )

    runtime.telemetry.record_turn(
        TurnTelemetry(
            session_id=session.session_id,
            turn_index=session.turn_count,
            stt_ms=stt_ms,
            llm_ms=llm_ms,
            fsm_ms=fsm_ms,
            tts_ms=tts_ms,
            total_ms=total_ms,
            stt_audio_sec=stt_audio_sec,
            llm_input_tokens=in_tokens,
            llm_output_tokens=out_tokens,
            tts_chars=tts_chars,
            cost_inr=cost_inr,
            cost_usd=cost_usd,
            cache_hit=cache_hit,
            fsm_state=session.state.value,
            pack_id=session.active_pack_id,
        )
    )
    runtime.telemetry.save_session(session)

    # 1. Assistant response
    candidate_cards: list[dict[str, Any]] | None = None
    raw_cands = fsm_res.prompt_spec.get("candidates")
    if isinstance(raw_cands, list):
        candidate_cards = [
            {
                "pack_id": pid,
                "title": live_packs[pid].name_en,
                "local_title": live_packs[pid].name_ta,
                "summary": live_packs[pid].description_en,
            }
            for pid in raw_cands
            if pid in live_packs
        ]

    await websocket.send_json(
        ServerEvent(
            event_type=WSEventType.ASSISTANT_RESPONSE,
            session_id=session.session_id,
            state=session.state,
            payload={
                "text": final_text,
                "response_intent": fsm_res.response_intent,
                "language": session.language,
                "active_pack_id": session.active_pack_id,
                "citations": fsm_res.citations,
                "eligibility_verdict": fsm_res.eligibility_verdict,
                "doc_plan": fsm_res.doc_plan,
                "mock_form": fsm_res.mock_form,
                "support_case": fsm_res.support_case,
                "audio_chunks_plan": fsm_res.audio_chunks_plan,
                "boundary_violations_blocked": out_guard.boundary_violations,
                "candidates": candidate_cards,
                "referrals": fsm_res.prompt_spec.get("referrals"),
            },
        ).model_dump(mode="json")
    )

    if tts_audio_b64 is not None:
        await websocket.send_json(
            ServerEvent(
                event_type=WSEventType.AUDIO_OUT,
                session_id=session.session_id,
                state=session.state,
                payload={
                    "audio_base64": tts_audio_b64,
                    "format": "audio/wav",
                    "cache_hit": cache_hit,
                    "char_count": tts_chars,
                },
            ).model_dump(mode="json")
        )

    guard_events = list(guard_res.redacted_fields) + list(out_guard.boundary_violations)
    if guard_res.escalate:
        guard_events.append(f"escalate:{guard_res.escalation_type}")
    if safety_unchecked:
        guard_events.append(f"safety_model_unavailable:{llm_meta_extract.error}")

    inspector = InspectorEvent(
        session_id=session.session_id,
        turn_index=session.turn_count,
        fsm_state=session.state,
        active_pack_id=session.active_pack_id,
        proxy_mode=session.proxy_mode,
        caller_role=session.caller_role,
        slots={
            k: {
                "name": v.name,
                "value": v.value,
                "unit": v.unit,
                "status": v.status.value,
                "confidence": v.confidence,
                "source_turn": v.source_turn,
                "high_stakes": v.high_stakes,
            }
            for k, v in session.slots.items()
        },
        rule_trace=fsm_res.rule_trace,
        citations=fsm_res.citations,
        latency_ms={
            "stt_ms": stt_ms,
            "llm_ms": llm_ms,
            "fsm_ms": fsm_ms,
            "tts_ms": tts_ms,
            "total_ms": total_ms,
        },
        cost_inr=cost_inr,
        cost_usd=cost_usd,
        guard_events=guard_events,
    )
    await websocket.send_json(
        ServerEvent(
            event_type=WSEventType.INSPECTOR_DEBUG,
            session_id=session.session_id,
            state=session.state,
            payload=inspector.model_dump(mode="json"),
        ).model_dump(mode="json")
    )


@router.websocket("/ws/citizen/{session_id}")
async def citizen_voice_ws(websocket: WebSocket, session_id: str) -> None:
    """Handle real-time bidirectional citizen audio/text, barge-in, and reconnect sync."""
    await websocket.accept()
    runtime = get_runtime(websocket)

    existing = runtime.telemetry.load_session(session_id)
    restored = existing is not None
    session = existing or CitizenSession(session_id=session_id)
    runtime.telemetry.save_session(session)

    await websocket.send_json(
        ServerEvent(
            event_type=WSEventType.SESSION_RESTORED,
            session_id=session_id,
            state=session.state,
            payload={
                "restored": restored,
                "turn_count": session.turn_count,
                "language": session.language,
                "low_literacy_mode": session.low_literacy_mode,
                "active_pack_id": session.active_pack_id,
                "proxy_mode": session.proxy_mode,
                "slots": {k: v.model_dump(mode="json") for k, v in session.slots.items()},
                "last_eligibility": session.last_eligibility,
                "last_doc_plan": session.last_doc_plan,
                "last_mock_form": session.last_mock_form,
            },
        ).model_dump(mode="json")
    )

    try:
        while True:
            raw_msg = await websocket.receive_json()
            try:
                event = ClientEvent.model_validate(raw_msg)
            except ValidationError as exc:
                await websocket.send_json(
                    ServerEvent(
                        event_type=WSEventType.ERROR,
                        session_id=session_id,
                        state=session.state,
                        payload={"error": "invalid_client_event", "details": str(exc)},
                    ).model_dump(mode="json")
                )
                continue

            if event.event_type in (WSEventType.CANCEL_TTS, WSEventType.BARGE_IN):
                await runtime.cancel_active_tts(session_id)
                await websocket.send_json(
                    ServerEvent(
                        event_type=WSEventType.TTS_CANCELLED,
                        session_id=session_id,
                        state=session.state,
                        payload={"cancelled": True},
                    ).model_dump(mode="json")
                )
                continue

            if event.event_type == WSEventType.SET_PREFERENCES:
                if "low_literacy_mode" in event.payload:
                    session.low_literacy_mode = bool(event.payload["low_literacy_mode"])
                runtime.telemetry.save_session(session)
                await websocket.send_json(
                    ServerEvent(
                        event_type=WSEventType.SESSION_RESTORED,
                        session_id=session_id,
                        state=session.state,
                        payload={
                            "restored": True,
                            "language": session.language,
                            "low_literacy_mode": session.low_literacy_mode,
                        },
                    ).model_dump(mode="json")
                )
                continue

            if event.event_type == WSEventType.UPDATE_SLOT:
                raw_slots = event.payload.get("slots", {})
                sanitized_slots: dict[str, Any] = {}
                for k, v in raw_slots.items():
                    if isinstance(v, str):
                        clean_val, _ = runtime.policy_guard.redact_pii(v)
                        sanitized_slots[k] = clean_val
                    else:
                        sanitized_slots[k] = v
                await _run_turn_pipeline(
                    websocket,
                    runtime,
                    session,
                    utterance="UPDATE_SLOT",
                    event_type="update_slot",
                    tts_enabled=bool(event.payload.get("tts_enabled", False)),
                    update_slots=sanitized_slots,
                )
                continue

            if event.event_type == WSEventType.TEXT_INPUT:
                if "low_literacy_mode" in event.payload:
                    session.low_literacy_mode = bool(event.payload["low_literacy_mode"])
                text = str(event.payload.get("text", ""))
                session.language = detect_language(text, session.language)
                await _run_turn_pipeline(
                    websocket,
                    runtime,
                    session,
                    utterance=text,
                    event_type="text_input",
                    asr_confidence=1.0,
                    tts_enabled=bool(event.payload.get("tts_enabled", False)),
                )
                continue

            if event.event_type == WSEventType.STATUS_PHOTO:
                await _run_turn_pipeline(
                    websocket,
                    runtime,
                    session,
                    utterance="",
                    event_type="status_photo",
                    tts_enabled=bool(event.payload.get("tts_enabled", True)),
                    photo=await _read_photo(runtime, session, event.payload),
                )
                continue

            if event.event_type == WSEventType.AUDIO_CHUNK:
                audio_b64 = str(event.payload.get("audio_base64", ""))
                audio_bytes = base64.b64decode(audio_b64) if audio_b64 else b""
                hotwords = _combined_hotwords(runtime, session.active_pack_id)
                stt_res = await runtime.speech_gateway.transcribe(
                    audio_bytes,
                    language=session.language,
                    hotwords=hotwords,
                    mock_transcript=event.payload.get("mock_transcript"),
                    mock_confidence=float(event.payload.get("mock_confidence", 0.95)),
                )
                session.language = detect_language(stt_res.transcript, session.language)
                sanitized_transcript, stt_redacted = runtime.policy_guard.redact_pii(
                    stt_res.transcript,
                    asked_for_number=waiting_for(session.support_case) == "record_number",
                )
                await websocket.send_json(
                    ServerEvent(
                        event_type=WSEventType.TRANSCRIPT,
                        session_id=session_id,
                        state=session.state,
                        payload={
                            "transcript": sanitized_transcript,
                            "language": session.language,
                            "confidence": stt_res.confidence,
                            "stt_ms": stt_res.stt_ms,
                        },
                    ).model_dump(mode="json")
                )
                await _run_turn_pipeline(
                    websocket,
                    runtime,
                    session,
                    utterance=sanitized_transcript,
                    event_type="audio_chunk",
                    asr_confidence=stt_res.confidence,
                    stt_ms=stt_res.stt_ms,
                    stt_audio_sec=stt_res.audio_duration_sec,
                    tts_enabled=bool(event.payload.get("tts_enabled", True)),
                    pre_redacted_fields=stt_redacted,
                )
                continue

            await websocket.send_json(
                ServerEvent(
                    event_type=WSEventType.ERROR,
                    session_id=session_id,
                    state=FSMState(session.state),
                    payload={"error": f"unsupported_event_type:{event.event_type}"},
                ).model_dump(mode="json")
            )
    except WebSocketDisconnect:
        return
    finally:
        await runtime.cancel_active_tts(session_id)
        runtime.telemetry.save_session(session)
