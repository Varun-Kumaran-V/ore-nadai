"""The app starts, and private numbers are removed."""

from app.core.policy_guard import PolicyGuard
from app.main import app
from app.models.protocol import WSEventType


def test_the_app_starts() -> None:
    assert app.title == "Ore Nadai API"
    assert WSEventType.AUDIO_CHUNK == "audio_chunk"


def test_policy_guard_redacts_otp_and_aadhaar() -> None:
    result = PolicyGuard().inspect_input("My OTP is 482910 and Aadhaar is 1234 5678 9012")
    assert "[REDACTED_OTP]" in result.sanitized_text
    assert "482910" not in result.sanitized_text
    assert "XXXX-XXXX-9012" in result.sanitized_text
    assert "1234 5678 9012" not in result.sanitized_text
