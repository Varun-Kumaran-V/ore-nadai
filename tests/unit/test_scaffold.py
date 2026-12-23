"""Smoke tests verifying scaffold imports and foundational invariants."""

from app.compiler import ingest_agent, qa_verifier, registry, schema_compiler
from app.core import doc_graph, fsm, policy_guard, rule_engine, telemetry
from app.main import app
from app.models import protocol, service_pack, session
from app.services import llm_router, mock_form, speech_gateway


def test_scaffold_imports_and_app() -> None:
    """Verify all backend modules import cleanly and FastAPI app initializes."""
    assert app.title == "Public-Service Navigator API"
    assert len(session.FSMState) == 13
    assert service_pack.PackStatus.LIVE == "LIVE"
    assert protocol.WSEventType.AUDIO_CHUNK == "audio_chunk"
    assert all(
        mod is not None
        for mod in (
            fsm,
            rule_engine,
            doc_graph,
            policy_guard,
            telemetry,
            speech_gateway,
            llm_router,
            mock_form,
            ingest_agent,
            schema_compiler,
            qa_verifier,
            registry,
        )
    )


def test_policy_guard_redacts_otp_and_aadhaar() -> None:
    """Verify zero-OTP and masked-Aadhaar redaction works."""
    guard = policy_guard.PolicyGuard()
    result = guard.inspect_input("My OTP is 482910 and Aadhaar is 1234 5678 9012")
    assert "[REDACTED_OTP]" in result.sanitized_text
    assert "482910" not in result.sanitized_text
    assert "XXXX-XXXX-9012" in result.sanitized_text
    assert "1234 5678 9012" not in result.sanitized_text
