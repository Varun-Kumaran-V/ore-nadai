"""Call states outside the support case: the first question, trust, poor audio and referrals."""

import pytest

from app.core.fsm import ConversationFSM, ExtractedTurnData, FSMTurnResult
from app.core.policy_guard import PolicyGuard
from app.models.session import CitizenSession, FSMState, SupportCase
from app.services.llm_router import LLMRouter


def say(session: CitizenSession, text: str, **options: object) -> FSMTurnResult:
    """One turn, read with the phrase lists alone."""
    options.setdefault("extraction", LLMRouter._heuristic_extract(text))
    return ConversationFSM().process_turn(
        session, text, guard_result=PolicyGuard().inspect_input(text), **options
    )


def test_a_vague_start_is_asked_what_stopped_and_the_scheme_name_then_opens_a_case() -> None:
    session = CitizenSession(session_id="t", language="en")
    assert say(session, "Need help for my mother").state == FSMState.DISAMBIGUATE
    assert (session.proxy_mode, session.caller_role) == (True, "caller")
    turn = say(session, "Widow pension")
    assert turn.response_intent == "support_question"
    assert session.support_case.scheme == "social_pension"


def test_a_trust_question_returns_to_the_same_place() -> None:
    session = CitizenSession(session_id="t", state=FSMState.SLOT_FILL)
    session.support_case = SupportCase(scheme="ration", state="Tamil Nadu", waiting_for="last_paid")
    turn = say(session, "Is this official government or will you steal my Aadhaar?")
    assert turn.state == FSMState.TRUST_SIDEBAR
    assert session.resume_state == FSMState.SLOT_FILL
    say(session, "October")
    assert session.state != FSMState.TRUST_SIDEBAR
    assert session.support_case.last_paid.endswith("-10")


def test_poor_audio_twice_moves_to_typing() -> None:
    session = CitizenSession(session_id="t")
    poor = {"asr_confidence": 0.3, "event_type": "audio_chunk"}
    assert say(session, "", **poor).response_intent == "asr_retry_once"
    assert say(session, "...", **poor).state == FSMState.MULTIMODAL_FALLBACK
    assert say(session, "help").state == FSMState.DISAMBIGUATE


@pytest.mark.parametrize(
    "said",
    [
        "I want to apply for a widow pension",
        "Widow pension venum",
        "விதவை பென்ஷனுக்கு எப்படி விண்ணப்பிக்கறது?",
        "मुझे विधवा पेंशन के लिए आवेदन करना है",
        "How do I get an income certificate?",
        "I want to apply for PM Awas housing scheme",
    ],
)
def test_applying_for_something_new_is_referred_and_never_judged(said: str) -> None:
    turn = say(CitizenSession(session_id="t", language="en"), said)
    assert (turn.state, turn.response_intent) == (FSMState.REFERRAL, "out_of_scope_referral")
    assert turn.demand_job_query == said
    assert turn.support_case is None
    assert "eligible" not in turn.prompt_spec["fallback_text"].lower()


def test_the_model_can_mark_a_request_as_outside_our_facts() -> None:
    turn = say(
        CitizenSession(session_id="t"),
        "ஒரு கடன் கிடைக்குமா?",
        extraction=ExtractedTurnData(out_of_scope=True, out_of_scope_topic="loan"),
    )
    assert (turn.state, turn.prompt_spec["topic"]) == (FSMState.REFERRAL, "loan")
