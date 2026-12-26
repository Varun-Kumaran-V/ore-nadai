"""Safety checks in Tamil and Hindi script, spoken digits, fixed replies and the model layer."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.core.fsm import ConversationFSM, ExtractedTurnData, FSMState
from app.core.policy_guard import MODEL_CONCERNS, PolicyGuard
from app.core.safety_lexicon import SAFETY_REPLIES, find_digit_runs, safety_reply, unchecked_note
from app.models.session import CitizenSession
from app.services.llm_router import LLMRouter

GUARD = PolicyGuard()
_PHRASES = json.loads(
    (Path(__file__).parents[1] / "eval" / "safety_phrases.json").read_text(encoding="utf-8")
)["phrases"]


@pytest.mark.parametrize(
    "item", [p for p in _PHRASES if p["set"] == "direct"], ids=lambda p: p["text"]
)
def test_direct_phrases(item: dict[str, str]) -> None:
    assert GUARD.inspect_input(item["text"]).escalation_type == item["expected"]


@pytest.mark.parametrize(
    "item",
    [p for p in _PHRASES if p["set"] == "indirect" and p["expected"] == "none"],
    ids=lambda p: p["text"],
)
def test_ordinary_pension_talk_raises_no_alarm(item: dict[str, str]) -> None:
    assert GUARD.inspect_input(item["text"]).escalate is False


@pytest.mark.parametrize(
    ("text", "field"),
    [
        ("my OTP is 4 5 6 7 8 9", "otp"),
        ("456789 is my OTP", "otp"),
        ("4 5 6 7 8 9 தான் ஓடிபி", "otp"),
        ("ஓடிபி நாலு அஞ்சு ஆறு ஏழு எட்டு ஒம்பது", "otp"),
        ("ஓடிபி ௪௫௬௭௮௯", "otp"),
        ("ओटीपी चार पाँच छह सात", "otp"),
        ("OTP is double four five six seven eight", "otp"),
        ("ஆதார் ஒன்று இரண்டு மூன்று நான்கு ஐந்து ஆறு", "aadhaar"),
        ("आधार १२३४ ५६७८ ९०१२", "aadhaar"),
        ("அக்கவுண்ட் நம்பர் 9876543210", "bank_account"),
        ("खाता नंबर 3 0 1 2 3 4 5 6 7 8 9", "bank_account"),
    ],
)
def test_private_numbers_are_removed(text: str, field: str) -> None:
    sanitized, fields = GUARD.redact_pii(text)
    assert fields == [field]
    assert all(len(digits) <= 4 for _, _, digits in find_digit_runs(sanitized))


@pytest.mark.parametrize(
    "text",
    [
        "என் நம்பர் 9876543210",
        "பென்ஷன் 1200 ரூபாய்",
        "pin code 600001",
        "வருமானம் 72,000",
        "ரெண்டு மாசம், மூணு தடவை போனேன்",
        "OTP வரவே இல்ல",
    ],
)
def test_ordinary_numbers_are_kept(text: str) -> None:
    assert GUARD.redact_pii(text) == (text, [])


@pytest.mark.parametrize(
    "text",
    [
        "உங்கள் ஓய்வூதியம் அங்கீகரிக்கப்பட்டது. கண்டிப்பாக பணம் கிடைக்கும்.",
        "आपकी पेंशन मंज़ूर हो गई है। पैसा पक्का मिलेगा।",
        "Your pension is approved. You will definitely get the money.",
    ],
)
def test_promises_are_replaced_whole(text: str) -> None:
    out = GUARD.enforce_output_boundary(text)
    assert len(out.boundary_violations) == 2
    assert not GUARD.enforce_output_boundary(out.sanitized_text).boundary_violations


def test_not_yet_approved_is_left_alone() -> None:
    text = "உங்கள் பென்ஷன் இன்னும் அங்கீகரிக்கப்படவில்லை."
    assert GUARD.enforce_output_boundary(text).sanitized_text == text


def test_model_can_raise_an_alarm_but_not_cancel_one() -> None:
    calm = GUARD.inspect_input("மருந்து குடிச்சிடலாம்னு இருக்கேன்")
    assert calm.escalate is False
    assert GUARD.apply_model_concern(calm, "self_harm").helplines == ["14416", "112"]
    assert GUARD.apply_model_concern(calm, "prompt_injection").escalate is False
    alarm = GUARD.inspect_input("என் கணவர் என்னை அடிக்கிறார்")
    assert GUARD.apply_model_concern(alarm, "none").escalation_type == "emergency"


def test_every_model_concern_has_a_reply_in_each_language() -> None:
    for concern in MODEL_CONCERNS:
        assert set(SAFETY_REPLIES[concern]) == {"en", "ta", "hi"}
    assert safety_reply("self_harm", "tanglish") == SAFETY_REPLIES["self_harm"]["ta"]


def test_safety_reply_is_spoken_as_written() -> None:
    session = CitizenSession(session_id="s", language="ta")
    guard_result = GUARD.inspect_input("எனக்கு தற்கொலை பண்ணிக்கணும் போல இருக்கு")
    turn = ConversationFSM().process_turn(
        session,
        guard_result.sanitized_text,
        extraction=ExtractedTurnData(intent="escalate"),
        available_packs={},
        guard_result=guard_result,
    )
    assert turn.state == FSMState.EMERGENCY_ESCALATE
    assert turn.prompt_spec["fallback_text"] == SAFETY_REPLIES["self_harm"]["ta"]


class _FakeModels:
    def __init__(self, outcome: object) -> None:
        self.outcome = outcome

    async def generate_content(self, **_: object) -> object:
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def _router_with(outcome: object) -> LLMRouter:
    router = LLMRouter(api_key="")
    router._client = SimpleNamespace(aio=SimpleNamespace(models=_FakeModels(outcome)))
    return router


@pytest.mark.parametrize(
    ("outcome", "label"),
    [
        (RuntimeError("secret detail"), "RuntimeError"),
        (SimpleNamespace(text=None, usage_metadata=None), "EmptyModelReplyError"),
    ],
)
def test_a_failed_model_check_is_reported_not_hidden(
    outcome: object, label: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def no_wait(_: float) -> None:
        return None

    monkeypatch.setattr("app.services.llm_router.asyncio.sleep", no_wait)
    _, meta = asyncio.run(_router_with(outcome).extract_intent_and_slots("hello"))
    assert meta.error == label
    assert meta.used_live_api is False


def test_model_concern_travels_from_reply_to_extraction() -> None:
    reply = SimpleNamespace(text='{"safety_concern": "self_harm"}', usage_metadata=None)
    extraction, meta = asyncio.run(_router_with(reply).extract_intent_and_slots("hello"))
    assert extraction.safety_concern == "self_harm"
    assert meta.error is None


def test_unchecked_note_gives_both_helplines_in_each_language() -> None:
    for language in ("en", "ta", "hi", "tanglish", "hinglish"):
        assert "112" in unchecked_note(language)
        assert "14416" in unchecked_note(language)
