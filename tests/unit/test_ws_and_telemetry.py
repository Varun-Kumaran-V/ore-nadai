"""Whole calls over the WebSocket, and the pages behind the Inspector."""

import base64
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.ws_citizen import CallRuntime
from app.core import support_words
from app.core.demand_queue import DemandQueue
from app.core.telemetry import TelemetryLedger
from app.main import create_app
from app.models.session import CitizenSession, SupportCase
from app.services.llm_router import LLMRouter
from app.services.speech_gateway import SpeechGateway
from app.services.status_photo import StatusReading


def _build_test_app(tmp_path: Path):
    runtime = CallRuntime(
        demand_queue=DemandQueue(tmp_path / "queue.json"),
        speech_gateway=SpeechGateway(cache_dir=tmp_path / "tts_cache", mock_mode=True),
        llm_router=LLMRouter(api_key=""),
        telemetry=TelemetryLedger(db_path=tmp_path / "test_telemetry.db"),
    )
    return create_app(runtime=runtime), runtime


def test_voice_turn_interruption_reconnect_and_records(tmp_path: Path) -> None:
    """A voice turn, stopping the reply, coming back to the same call, and the Inspector pages."""
    app, _ = _build_test_app(tmp_path)
    session_id = "ws-test-01"

    with TestClient(app) as client:
        with client.websocket_connect(f"/ws/citizen/{session_id}") as ws:
            start = ws.receive_json()
            assert start["event_type"] == "session_restored"
            assert start["payload"]["restored"] is False

            said = "Amma widow pension varala, my OTP is 123456 and Aadhaar 1234 5678 9012"
            ws.send_json(
                {
                    "event_type": "audio_chunk",
                    "session_id": session_id,
                    "payload": {
                        "audio_base64": base64.b64encode(b"RIFFmock").decode("ascii"),
                        "tts_enabled": True,
                        "mock_transcript": said,
                        "mock_confidence": 0.94,
                    },
                }
            )
            transcript = ws.receive_json()
            assert transcript["event_type"] == "transcript"
            assert "123456" not in transcript["payload"]["transcript"]
            assert "XXXX-XXXX-9012" in transcript["payload"]["transcript"]

            reply = ws.receive_json()
            assert reply["event_type"] == "assistant_response"
            assert reply["payload"]["response_intent"] == "support_question"
            assert ws.receive_json()["event_type"] == "audio_out"

            debug = ws.receive_json()
            assert debug["event_type"] == "inspector_debug"
            assert debug["payload"]["turn_index"] == 1
            assert {"otp", "aadhaar"} <= set(debug["payload"]["guard_events"])
            case = debug["payload"]["case"]
            assert case["known"]["scheme"] == "social_pension"
            assert case["known"]["person"] == "mother"
            assert case["reason"] is None and "name_mismatch" in case["still_possible"]

            ws.send_json({"event_type": "cancel_tts", "session_id": session_id, "payload": {}})
            assert ws.receive_json()["event_type"] == "tts_cancelled"

        with client.websocket_connect(f"/ws/citizen/{session_id}") as ws:
            again = ws.receive_json()["payload"]
            assert (again["restored"], again["turn_count"]) == (True, 1)

        assert client.get("/health").json()["status"] == "ok"
        guide = client.get("/api/admin/guide").json()
        assert (guide["schemes"], guide["reasons"], guide["questions"]) == (8, 21, 16)
        totals = client.get("/api/admin/telemetry").json()
        assert (totals["total_turns"], totals["total_sessions"]) == (1, 1)
        audit = client.get(f"/api/admin/sessions/{session_id}/audit").json()
        assert len(audit["telemetry_turns"]) == 1
        assert client.get("/api/admin/sessions/nobody/audit").status_code == 404
        assert client.post("/api/admin/cache/prewarm").json()["warmed"] == 3


def test_a_request_we_cannot_answer_is_kept_for_people_to_read(tmp_path: Path) -> None:
    app, _ = _build_test_app(tmp_path)
    with TestClient(app) as client:
        with client.websocket_connect("/ws/citizen/new-scheme") as ws:
            ws.receive_json()
            text = "I want to apply for a widow pension, my OTP is 123456"
            payload = {"text": text, "tts_enabled": False}
            ws.send_json({"event_type": "text_input", "session_id": "new-scheme", "payload": payload})
            assert ws.receive_json()["payload"]["response_intent"] == "out_of_scope_referral"
        jobs = client.get("/api/admin/queue").json()["jobs"]
    assert [job["status"] for job in jobs] == ["QUEUED"]
    assert "123456" not in str(jobs)


def test_a_session_saved_by_an_older_version_starts_afresh(tmp_path: Path) -> None:
    app, runtime = _build_test_app(tmp_path)
    runtime.telemetry.save_session(CitizenSession(session_id="old"))
    with sqlite3.connect(runtime.telemetry.db_path) as db:
        old = {"session_id": "old", "state": "INTAKE", "a_field_we_removed": None}
        db.execute("UPDATE citizen_sessions SET session_json = ?", (json.dumps(old),))
    with TestClient(app) as client, client.websocket_connect("/ws/citizen/old") as ws:
        start = ws.receive_json()
    assert (start["state"], start["payload"]["restored"]) == ("INTAKE", False)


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
