"""Integration tests for WebSocket Loop 1 runtime, TTS caching, telemetry, and REST admin."""

import base64
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.ws_citizen import Loop1Runtime
from app.compiler.registry import ServicePackRegistry
from app.core import support_words
from app.core.telemetry import TelemetryLedger
from app.main import create_app
from app.models.session import SupportCase
from app.services.llm_router import LLMRouter
from app.services.speech_gateway import SpeechGateway
from app.services.status_photo import StatusReading


def _build_test_app(tmp_path: Path):
    db_path = tmp_path / "test_telemetry.db"
    cache_dir = tmp_path / "tts_cache"
    runtime = Loop1Runtime(
        registry=ServicePackRegistry(),
        speech_gateway=SpeechGateway(cache_dir=cache_dir, mock_mode=True),
        llm_router=LLMRouter(api_key=""),
        telemetry=TelemetryLedger(db_path=db_path),
    )
    return create_app(runtime=runtime), runtime


def test_websocket_voice_barge_in_reconnect_and_audit(tmp_path: Path) -> None:
    """Verify audio_chunk, TTS cache hit, cancel_tts barge-in, update_slot, reconnect, and REST."""
    app, runtime = _build_test_app(tmp_path)
    session_id = "ws-test-01"

    with TestClient(app) as client:
        with client.websocket_connect(f"/ws/citizen/{session_id}") as ws:
            restored_msg = ws.receive_json()
            assert restored_msg["event_type"] == "session_restored"
            assert restored_msg["payload"]["restored"] is False

            # Voice turn with mock_transcript & OTP/Aadhaar PII to verify redaction before telemetry
            audio_b64 = base64.b64encode(b"RIFFmock").decode("ascii")
            ws.send_json(
                {
                    "event_type": "audio_chunk",
                    "session_id": session_id,
                    "payload": {
                        "audio_base64": audio_b64,
                        "language": "tanglish",
                        "tts_enabled": True,
                        "mock_transcript": "Widow pension venum, my OTP is 123456 and Aadhaar 1234 5678 9012",
                        "mock_confidence": 0.94,
                    },
                }
            )
            transcript_msg = ws.receive_json()
            assert transcript_msg["event_type"] == "transcript"
            assert "123456" not in transcript_msg["payload"]["transcript"]
            assert "XXXX-XXXX-9012" in transcript_msg["payload"]["transcript"]

            assistant_msg = ws.receive_json()
            assert assistant_msg["event_type"] == "assistant_response"
            assert assistant_msg["payload"]["active_pack_id"] == "TN-DWP"

            audio_msg = ws.receive_json()
            assert audio_msg["event_type"] == "audio_out"
            assert audio_msg["payload"]["cache_hit"] is False

            inspector_msg = ws.receive_json()
            assert inspector_msg["event_type"] == "inspector_debug"
            assert inspector_msg["payload"]["turn_index"] == 1
            assert "otp" in inspector_msg["payload"]["guard_events"]
            assert "aadhaar" in inspector_msg["payload"]["guard_events"]

            # Barge-in CANCEL_TTS
            ws.send_json({"event_type": "cancel_tts", "session_id": session_id, "payload": {}})
            cancel_msg = ws.receive_json()
            assert cancel_msg["event_type"] == "tts_cancelled"
            assert cancel_msg["payload"]["cancelled"] is True

            # UPDATE_SLOT fills all slots directly & triggers evaluation
            ws.send_json(
                {
                    "event_type": "update_slot",
                    "session_id": session_id,
                    "payload": {
                        "slots": {
                            "applicant_age": 48,
                            "marital_status": "widow",
                            "residency_state": "Tamil Nadu",
                            "district": "Madurai",
                            "annual_household_income": {"value": 5000, "unit": "monthly"},
                            "receives_other_pension": False,
                            "remarried": False,
                            "has_valid_income_certificate": True,
                        }
                    },
                }
            )
            eval_resp = ws.receive_json()
            assert eval_resp["event_type"] == "assistant_response"
            assert eval_resp["payload"]["eligibility_verdict"] == "ELIGIBLE"
            assert eval_resp["payload"]["mock_form"]["official_submission"] is False
            assert "DRAFT" in eval_resp["payload"]["mock_form"]["watermark"]

            eval_inspector = ws.receive_json()
            assert eval_inspector["event_type"] == "inspector_debug"
            assert "TN-DWP-INCOME-CAP" in [
                r["rule_id"] for r in eval_inspector["payload"]["rule_trace"]
            ]
            ws.close()

        # Reconnect restores saved state cleanly
        with client.websocket_connect(f"/ws/citizen/{session_id}") as ws_re:
            re_msg = ws_re.receive_json()
            assert re_msg["event_type"] == "session_restored"
            assert re_msg["payload"]["restored"] is True
            assert re_msg["payload"]["active_pack_id"] == "TN-DWP"
            assert re_msg["payload"]["turn_count"] == 2
            ws_re.close()

        # REST Admin endpoints
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        packs_resp = client.get("/api/admin/packs")
        assert packs_resp.status_code == 200
        live_ids = [p["pack_id"] for p in packs_resp.json()["live"]]
        assert "TN-DWP" in live_ids and "TN-INC" in live_ids

        tel_resp = client.get("/api/admin/telemetry")
        assert tel_resp.status_code == 200
        assert tel_resp.json()["total_turns"] == 2
        assert tel_resp.json()["total_sessions"] == 1

        audit_resp = client.get(f"/api/admin/sessions/{session_id}/audit")
        assert audit_resp.status_code == 200
        assert len(audit_resp.json()["telemetry_turns"]) == 2

        prewarm_resp = client.post("/api/admin/cache/prewarm")
        assert prewarm_resp.status_code == 200
        assert prewarm_resp.json()["warmed"] == 3
        assert len(list((tmp_path / "tts_cache").glob("*.wav"))) >= 3
        assert runtime.telemetry.get_summary()["total_turns"] == 2


def test_caller_hears_a_helpline_when_the_model_check_fails(tmp_path: Path) -> None:
    """A turn the model could not check still tells the caller where to get help."""
    app, runtime = _build_test_app(tmp_path)

    class _BrokenModels:
        async def generate_content(self, **_: object) -> object:
            raise TimeoutError

    runtime.llm_router._client = SimpleNamespace(aio=SimpleNamespace(models=_BrokenModels()))
    with TestClient(app) as client, client.websocket_connect("/ws/citizen/ws-broken") as ws:
        ws.receive_json()
        ws.send_json(
            {
                "event_type": "text_input",
                "session_id": "ws-broken",
                "payload": {"text": "Widow pension venum", "tts_enabled": False},
            }
        )
        reply = ws.receive_json()
        assert reply["event_type"] == "assistant_response"
        assert "14416" in str(reply["payload"])
        debug = ws.receive_json()
        assert "safety_model_unavailable:TimeoutError" in str(debug["payload"])


def test_support_call_over_the_websocket_with_photo_and_news(tmp_path: Path) -> None:
    """A whole call: typed turns, a photo of the status page, live news, then the exact fix."""

    class FakeResearch:
        started: list[str] = []

        def start(self, case: SupportCase) -> None:
            self.started.append(str(case.scheme))

        async def results(self, case: SupportCase, wait_seconds: float = 0.0) -> list[dict]:
            text = {"en": "Camps are open.", "ta": "கேம்ப் நடக்குது.", "hi": "कैंप खुले हैं।"}
            return [
                {
                    "about": "name_mismatch", "text": text, "source": "The Hindu",
                    "url": "https://example.in", "published": "2026-12-20", "official": False,
                }
            ]

    class FakePhotoReader:
        async def read(self, photo: bytes, mime_type: str, scheme: str | None) -> StatusReading:
            assert (photo, mime_type, scheme) == (b"page", "image/jpeg", "social_pension")
            return StatusReading(
                readable=True, status_text="Name mismatch", cause="name_mismatch",
                scheme="none", last_paid_month="", aadhaar_bank="not_shown",
            )

    app, runtime = _build_test_app(tmp_path)
    runtime.research, runtime.photo_reader = FakeResearch(), FakePhotoReader()
    replies = []
    with TestClient(app) as client, client.websocket_connect("/ws/citizen/support") as ws:
        ws.receive_json()

        def send(event_type: str, payload: dict) -> dict:
            ws.send_json({"event_type": event_type, "session_id": "support", "payload": payload})
            reply = ws.receive_json()
            assert reply["event_type"] == "assistant_response", reply
            assert ws.receive_json()["event_type"] == "inspector_debug"
            replies.append(reply["payload"])
            return reply["payload"]

        quiet = {"tts_enabled": False}
        for text in ("அம்மா முதியோர் பென்ஷன் வரல, மதுரை", "ஆகஸ்ட்", "123456789"):
            send("text_input", {"text": text, **quiet})
        assert "nsap" in replies[-1]["support_case"]["open_page"]["url"]

        bad = send("status_photo", {"image_base64": "%%%", "mime_type": "image/jpeg", **quiet})
        assert bad["text"].startswith(support_words.PHOTO_NOT_READ["ta"])
        photo = base64.b64encode(b"page").decode("ascii")
        send("status_photo", {"image_base64": photo, "mime_type": "image/jpeg", **quiet})
        assert replies[-1]["response_intent"] == "support_confirm"
        result = send("text_input", {"text": "ஆமா", **quiet})

    assert result["support_case"]["cause"] == "name_mismatch"
    assert result["support_case"]["basis"] == "photo"
    assert "கேம்ப் நடக்குது." in result["text"]
    assert FakeResearch.started[0] == "social_pension"
