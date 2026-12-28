"""Calls about support that stopped: the right questions, a proven reason, and the exact fix."""

import asyncio
import json
import re
from datetime import date
from types import SimpleNamespace

import pytest

from app.core import support_words as words
from app.core.fsm import ConversationFSM, ExtractedTurnData, FSMTurnResult
from app.core.language import detect_language
from app.core.policy_guard import PolicyGuard
from app.core.support_case import case_file, find_reason, open_causes, remedy
from app.core.support_cues import (
    NOTHING,
    find_last_paid,
    find_record_number,
    starts_a_case,
)
from app.core.support_guide import get_guide
from app.core.support_talk import take_turn, waiting_for
from app.models.session import CitizenSession, FSMState, SupportCase
from app.services.llm_router import LLMRouter

GUIDE = get_guide()
TODAY = date(2026, 12, 26)
LANGS = ("en", "ta", "hi")


def call(*said: str) -> tuple[SupportCase, list[FSMTurnResult]]:
    """Run a whole call without the language model, the way the websocket does."""
    guard, router, fsm = PolicyGuard(), LLMRouter(api_key=""), ConversationFSM()
    session, turns = CitizenSession(session_id="t"), []
    for text in said:
        checked = guard.inspect_input(text)
        session.language = detect_language(checked.sanitized_text, session.language)
        extraction, _ = asyncio.run(
            router.extract_intent_and_slots(
                checked.sanitized_text,
                language=session.language,
                expected_slot=waiting_for(session.support_case),
            )
        )
        turns.append(
            fsm.process_turn(
                session,
                checked.sanitized_text,
                extraction=extraction,
                available_packs={},
                guard_result=checked,
            )
        )
    assert session.support_case is not None
    return session.support_case, turns


def spoken(turn: FSMTurnResult) -> str:
    return str(turn.prompt_spec["fallback_text"])


# --- Whole calls ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("said", "cause"),
    [
        (("அம்மாவுக்கு பென்ஷன் வரல", "முதியோர் பென்ஷன்", "மதுரை", "ஆகஸ்ட்", "4101", "ஆமா"), "aadhaar_not_linked"),
        (("பாட்டி முதியோர் பென்ஷன் வரல, சேலம்", "ஆகஸ்ட்", "4102", "ஆமா"), "account_inactive"),
        (
            ("पापा को पीएम किसान की किस्त नहीं आई", "जून में आई थी", "नंबर नहीं है", "कुछ नहीं बताया",
             "हाँ हो गई", "हाँ जुड़ी है", "हाँ मम्मी को भी मिलता है", "हाँ सही है"),
            "under_verification",
        ),
        (
            ("ration shop refused to give rice", "Madurai", "October",
             "they said fingerprint not working", "yes"),
            "ration_ekyc",
        ),
        (
            ("gas subsidy varala", "september", "illa", "onnum illa", "aama ujjwala", "anju cylinder", "aama"),
            "lpg_limit",
        ),
        (
            ("மகளிர் உரிமை தொகை நின்னுடுச்சு", "அக்டோபர்", "இல்ல", "SMS வந்துச்சு, தகுதி இல்லன்னு", "ஆமா"),
            "removed",
        ),
        (
            ("My father's PF pension stopped", "last month", "bank said life certificate expired", "yes"),
            "life_certificate",
        ),
        (
            ("scholarship amount not received", "never", "no", "nothing", "no, college has not done it", "yes"),
            "institute_pending",
        ),
        (("amma pension stopped", "old age pension", "நாமக்கல்", "august se nahi aaya", "4101", "haan"), "aadhaar_not_linked"),
    ],
)
def test_call_ends_with_the_proven_reason_and_fix(said: tuple[str, ...], cause: str) -> None:
    case, turns = call(*said)
    result = turns[-1].support_case
    assert case.done
    assert result is not None
    assert (result["proven"], result["cause"]) == (True, cause)
    assert result["reason"] in spoken(turns[-1]) or result["news"]
    assert all(step in spoken(turns[-1]) for step in result["fix"])
    assert result["where_to_go"] and result["sources"]
    assert result["how_we_know"]
    # One summary, and never a read-back before it.
    intents = [t.response_intent for t in turns]
    assert intents.count("support_confirm") == 1
    assert intents[-2:] == ["support_confirm", "support_result"]


def test_a_bare_pension_is_asked_for_its_scheme_name() -> None:
    _, turns = call("அம்மாவுக்கு பென்ஷன் வரல")
    assert words.ASK["pension_scheme"]["ta"] in spoken(turns[-1])


def test_yearly_scan_question_uses_everyday_words() -> None:
    assert GUIDE.checks["year_scan"].ask["ta"] == "இந்த வருஷம் face இல்லன்னா finger scan பண்ணீங்களா?"


def test_nothing_proven_gives_no_reason_and_asks_for_proof() -> None:
    case, turns = call(
        "मेरी छात्रवृत्ति नहीं आई", "कभी नहीं आई", "नंबर नहीं है", "कुछ नहीं", "हाँ कॉलेज ने कर दिया",
        "पता नहीं", "बाद में", "एक ही खाता है", "पता नहीं", "पता नहीं", "हाँ",
    )
    result = turns[-1].support_case
    assert result is not None
    assert result["proven"] is False
    assert "cause" not in result
    assert result["still_possible"]
    assert not case.done

    # The proof the caller brings back is understood, and the next open reason comes up.
    before = len(open_causes(case, GUIDE, TODAY))
    turn = take_turn(case, "एक्टिव दिखा रहा है", {}, GUIDE, "hinglish", TODAY)
    assert turn.intent == "support_needs_proof"
    assert len(open_causes(case, GUIDE, TODAY)) < before
    turn = take_turn(case, "बैंक ने कहा खाता इनएक्टिव है", {}, GUIDE, "hinglish", TODAY)
    assert turn.intent == "support_result"
    assert turn.result is not None
    assert turn.result["cause"] == "account_inactive"


def test_a_correction_changes_only_what_was_wrong() -> None:
    case, turns = call(
        "மகளிர் உரிமை தொகை நின்னுடுச்சு", "அக்டோபர்", "இல்ல", "SMS வந்துச்சு, தகுதி இல்லன்னு",
        "இல்ல தப்பு", "கடைசியா நவம்பர்ல வந்துச்சு",
    )
    assert turns[-2].prompt_spec["fallback_text"] == words.ASK["what_to_change"]["ta"]
    assert (case.last_paid, case.told) == ("2026-11", "removed")
    assert turns[-1].response_intent == "support_confirm"


def test_two_unclear_replies_hand_over_to_a_person() -> None:
    _, turns = call("அம்மா பென்ஷன் வரல", "என்னது", "ஹலோ")
    assert turns[-1].response_intent == "support_hand_over"
    assert "1100" in spoken(turns[-1])


def test_questions_after_the_result_and_a_second_case() -> None:
    case, turns = call(
        "அம்மா முதியோர் பென்ஷன் வரல, மதுரை", "ஆகஸ்ட்", "4102", "ஆமா", "எங்க போகணும்?", "நன்றி",
        "ரேஷன் கடையில அரிசி குடுக்க மாட்டேங்குறாங்க",
    )
    assert words.PLACES["bank"]["ta"] in spoken(turns[4])
    assert spoken(turns[5]) == words.GOODBYE["ta"]
    assert (case.scheme, case.done) == ("ration", False)


def test_danger_words_come_before_the_case() -> None:
    guard = PolicyGuard()
    checked = guard.inspect_input("பென்ஷன் வரல, எனக்கு வாழவே பிடிக்கல")
    turn = ConversationFSM().process_turn(
        CitizenSession(session_id="t", language="ta"),
        checked.sanitized_text,
        available_packs={},
        guard_result=checked,
    )
    assert turn.state == FSMState.EMERGENCY_ESCALATE


def test_a_reason_given_first_is_remembered() -> None:
    case, _ = call("அப்பா இறந்துட்டாருன்னு பதிவு பண்ணி பென்ஷன நிறுத்திட்டாங்க", "முதியோர் பென்ஷன்")
    assert case.told == "recorded_dead"


def test_a_past_death_is_not_read_as_a_wrong_record() -> None:
    case, _ = call("என் வீட்டுக்காரர் இறந்துட்டாரு, விதவை பென்ஷன் வரல")
    assert (case.scheme, case.told) == ("social_pension", None)


# --- Proof ---------------------------------------------------------------------------------


def _case(**facts: object) -> SupportCase:
    return SupportCase.model_validate({"scheme": "social_pension", "state": "Tamil Nadu", **facts})


def test_unanswered_and_unsure_checks_prove_nothing() -> None:
    answers = {check: "not_sure" for check in GUIDE.schemes["social_pension"].checks}
    assert find_reason(_case(told=NOTHING, last_paid="2026-08", answers=answers), GUIDE, TODAY) is None


def test_a_record_beats_what_someone_said() -> None:
    case = _case(told="removed", record=GUIDE.practice["4101"].model_dump())
    found = find_reason(case, GUIDE, TODAY)
    assert found is not None
    assert (found.cause, found.basis) == ("aadhaar_not_linked", "record")


@pytest.mark.parametrize(
    ("last_paid", "today", "cause"),
    [("2026-08", TODAY, None), ("2026-12", date(2027, 2, 10), "yearly_check")],
)
def test_a_missed_yearly_scan_counts_only_after_the_deadline(
    last_paid: str, today: date, cause: str | None
) -> None:
    case = _case(told=NOTHING, last_paid=last_paid, answers={"year_scan": "not_done"})
    found = find_reason(case, GUIDE, today)
    assert (found.cause if found else None) == cause


def test_last_month_used_is_not_read_as_last_month_paid() -> None:
    case = _case(last_paid="2026-08", waiting_for="account_used", skipped=["record_number"], told=NOTHING)
    take_turn(case, "போன மாசம் எடுத்தேன்", {"last_paid_month": "2026-11"}, GUIDE, "tanglish", TODAY)
    assert case.last_paid == "2026-08"
    assert case.answers["account_used"] == "recent"


@pytest.mark.parametrize("scheme_id", list(GUIDE.schemes))
@pytest.mark.parametrize("lang", LANGS)
def test_every_reason_has_a_fix_in_every_language(scheme_id: str, lang: str) -> None:
    for cause in GUIDE.schemes[scheme_id].causes:
        fix = remedy(SupportCase(scheme=scheme_id), GUIDE, cause, lang, TODAY)
        assert fix.why and fix.fix, cause
        # A scheme outside our list has its own rules, so only the live search can name a source.
        # Comparing two names needs no source, and our pages on it speak for Tamil Nadu only.
        assert fix.source_ids or scheme_id == "other" or cause == "name_mismatch", cause
        assert words.PLACES[fix.place][lang]
        assert all(words.PAPERS[paper][lang] for paper in fix.take)
        assert words.SHORT_CAUSE[cause][lang]


def test_no_sentence_uses_the_book_word_for_pension() -> None:
    source = "".join(
        str(value) for name, value in vars(words).items() if name.isupper() and name != "LETTER"
    )
    assert "ஓய்வூதிய" not in source


# --- Listening -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "month"),
    [
        ("ஆகஸ்ட்ல இருந்து வரல", "2026-07"),
        ("not since September", "2026-08"),
        ("जनवरी से नहीं आया", "2025-12"),
        ("மூணு மாசமா வரல", "2026-09"),
        ("ஆகஸ்ட்", "2026-08"),
        ("last month", "2026-11"),
        ("ஒரு தடவை கூட வரல", "never"),
    ],
)
def test_last_payment_month(text: str, month: str) -> None:
    assert find_last_paid(text, TODAY, asked=True) == month


@pytest.mark.parametrize(
    ("text", "number"),
    [("நம்பர் 4101", "4101"), ("41 01", "4101"), ("1234 5678 9012", None), ("no number", None)],
)
def test_long_numbers_are_never_kept(text: str, number: str | None) -> None:
    assert find_record_number(text) == number


@pytest.mark.parametrize("text", ["1234 5678 9012", "98765432101", "XXXX-XXXX-9012"])
def test_a_long_number_opens_the_official_page(text: str) -> None:
    case = _case(last_paid="2026-08", waiting_for="record_number")
    turn = take_turn(case, text, {}, GUIDE, "ta", TODAY)
    assert (case.record_number, case.waiting_for) == ("hidden", "status_page")
    assert turn.result is not None
    assert turn.result["open_page"]["url"].startswith("https://nsap")


@pytest.mark.parametrize(
    ("text", "starts"),
    [
        ("Government money has not come", True),
        ("पैसा नहीं आया", True),
        ("கேஸ் மானியம் வரல", True),
        ("I want to apply for widow pension", False),
        ("வருமான சான்றிதழ் வேணும்", False),
        ("scholarship apply pannanum", False),
    ],
)
def test_when_a_case_starts(text: str, starts: bool) -> None:
    assert starts_a_case(text) is starts


# --- Photos and live news ------------------------------------------------------------------

PHOTO = {
    "readable": True, "status_text": "", "cause": "none", "scheme": "none",
    "last_paid_month": "", "aadhaar_bank": "not_shown",
}


def test_a_photo_of_the_status_page_proves_the_reason() -> None:
    case = _case(last_paid="2026-08", record_number="77777", waiting_for="status_page")
    turn = take_turn(case, "", {"photo": {**PHOTO, "cause": "name_mismatch"}}, GUIDE, "ta", TODAY)
    assert turn.intent == "support_confirm"
    found = find_reason(case, GUIDE, TODAY)
    assert found is not None
    assert (found.cause, found.basis) == ("name_mismatch", "photo")


def test_a_blurred_photo_is_asked_for_again() -> None:
    case = _case(last_paid="2026-08", record_number="77777", waiting_for="status_page")
    turn = take_turn(case, "", {"photo": {"readable": False}}, GUIDE, "en", TODAY)
    assert turn.text.startswith(words.PHOTO_NOT_READ["en"])
    assert case.waiting_for == "status_page"


def test_a_photo_without_a_reason_moves_to_the_next_question() -> None:
    case = _case(last_paid="2026-08", record_number="77777", waiting_for="status_page")
    turn = take_turn(case, "", {"photo": PHOTO}, GUIDE, "en", TODAY)
    assert turn.text.startswith(words.PHOTO_NO_REASON["en"])
    assert case.waiting_for == "told"


def test_live_news_is_told_but_proves_nothing() -> None:
    text = {"en": "Special camps are on.", "ta": "கேம்ப் நடக்குது.", "hi": "कैंप चल रहे हैं।"}
    item = {"about": "removed", "text": text, "source": "The Hindu", "url": "https://x", "published": None, "official": False}
    case = SupportCase(
        scheme="other", scheme_name="maternity benefit", state="Kerala", last_paid="2026-09",
        told=NOTHING, news=[item], waiting_for="confirm",
        answers={"aadhaar_link": "linked", "other_account": "only_one", "account_used": "recent", "names": "same"},
    )
    turn = take_turn(case, "yes", {}, GUIDE, "en", TODAY)
    assert turn.intent == "support_needs_proof"
    assert "Special camps are on." in turn.text
    assert turn.result is not None
    assert turn.result["live_news"][0]["text"] == "Special camps are on."


def test_every_reply_in_a_call_keeps_the_callers_language() -> None:
    _, turns = call("राशन नहीं मिल रहा", "பாட்னா bihar", "जुलाई", "அட்டை block", "हाँ")
    assert re.search(r"[\u0900-\u097f]", spoken(turns[0]))
    assert re.search(r"[\u0900-\u097f]", spoken(turns[2]))


def _reply(site: str, website: str) -> SimpleNamespace:
    from app.services.scheme_research import _Finding, _Findings

    finding = _Finding(
        about="removed", say_en="a", say_ta="b", say_hi="c", website=website,
        source_name="n", published="2026-12-20",
    )
    chunk = SimpleNamespace(web=SimpleNamespace(title=site, uri="https://redirect"))
    metadata = SimpleNamespace(grounding_chunks=[chunk])
    return SimpleNamespace(
        text=_Findings(findings=[finding]).model_dump_json(),
        candidates=[SimpleNamespace(grounding_metadata=metadata)],
    )


@pytest.mark.parametrize(
    ("site", "website", "kept"),
    [
        ("thehindu.com", "www.thehindu.com", 1),
        ("tn.gov.in", "https://tn.gov.in/x", 1),
        ("someblog.com", "someblog.com", 0),
        ("someblog.com", "thehindu.com", 0),
        ("nottn.gov.in.evil.com", "nottn.gov.in.evil.com", 0),
    ],
)
def test_only_pages_google_really_opened_are_kept(site: str, website: str, kept: int) -> None:
    from app.services.scheme_research import SchemeResearch

    sent: list[str] = []

    async def generate_content(**request: object) -> SimpleNamespace:
        sent.append(str(request["contents"]))
        return _reply(site, website)

    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))

    async def search() -> list[dict[str, object]]:
        research = SchemeResearch(client)
        case = SupportCase(
            scheme="ration", state="Bihar", district="Patna", person="mother", record_number="4321"
        )
        research.start(case)
        research.start(case)
        return await research.results(case, wait_seconds=1.0)

    assert len(asyncio.run(search())) == kept
    assert len(sent) == 1
    assert "Bihar" in sent[0]
    assert not re.search(r"Patna|mother|4321", sent[0])


def test_unproven_case_opens_the_page_that_settles_it() -> None:
    case = SupportCase(scheme="scholarship", last_paid="never", told=NOTHING, confirmed=True)
    case.answers = {"college_stage": "done"}
    file = case_file(case, GUIDE, "hi", TODAY)
    assert "uidai" in file["open_page"]["url"]


def test_the_letter_fits_the_office_it_goes_to() -> None:
    bank = _case(pension_kind="old_age", last_paid="2026-08", told="aadhaar_not_linked")
    letter = case_file(bank, GUIDE, "ta", TODAY)["letter"]
    assert words.PENSION_KINDS["old_age"]["ta"] in letter
    assert words.LETTER_REQUEST["bank"]["ta"] in letter
    office = _case(last_paid="2026-08", told="recorded_dead")
    assert words.LETTER_REQUEST["office"]["en"] in case_file(office, GUIDE, "en", TODAY)["letter"]
    assert set(words.LETTER_CAUSE_TA) == set(GUIDE.causes)


def test_a_state_helpline_is_not_given_to_callers_from_other_states() -> None:
    case = SupportCase(scheme="other", state="Kerala", last_paid="never", told=NOTHING)
    case.answers = {
        "aadhaar_link": "linked", "other_account": "only_one", "account_used": "recent",
        "names": "same",
    }
    file = case_file(case, GUIDE, "en", TODAY)
    assert file["phone"] is None
    assert "1100" not in json.dumps(file)
    assert "pgportal.gov.in" in json.dumps(file)
    tamil_nadu = SupportCase(scheme="other", state="Tamil Nadu", last_paid="never", told=NOTHING)
    assert case_file(tamil_nadu, GUIDE, "en", TODAY)["phone"] == "1100"


# --- Found by playing the test calls through real speech and the live model -------------------


def model_turn(case: SupportCase, said: str, **slots: object) -> str:
    return take_turn(case, said, slots, GUIDE, "en", TODAY).text


def test_an_unknown_from_the_model_does_not_break_the_call() -> None:
    case = SupportCase(scheme="ration", state="Tamil Nadu", last_paid="2026-10", told=NOTHING)
    case.waiting_for = "ration_gap"
    unknown = {"unknown_by_user": True}
    model_turn(case, "தெரியல", answer=unknown, told_reason=unknown, person=unknown, support_scheme=unknown)
    assert case.answers == {"ration_gap": "not_sure"}


def test_a_reason_from_the_model_counts_only_when_we_asked_for_it() -> None:
    case = SupportCase()
    model_turn(case, "The ration shop refused rice", support_scheme="ration", told_reason="ration_ekyc")
    assert case.told is None
    case.waiting_for = "told"
    model_turn(case, "They want my thumb thing done", told_reason="ration_ekyc")
    assert case.told == "ration_ekyc"


def test_repeating_the_reason_after_the_summary_confirms_it() -> None:
    case = SupportCase(scheme="ration", state="Tamil Nadu", last_paid="2026-10", told="ration_ekyc")
    case.waiting_for = "confirm"
    take_turn(case, "They said the e-KYC is not finished", {}, GUIDE, "en", TODAY)
    assert case.confirmed


def test_a_clear_word_with_a_low_speech_score_is_still_heard() -> None:
    fsm, session = ConversationFSM(), CitizenSession(session_id="t")
    session.support_case = SupportCase(scheme="ration", waiting_for="place")
    fsm.process_turn(
        session,
        "Chennai.",
        available_packs={},
        guard_result=PolicyGuard().inspect_input(""),
        asr_confidence=0.42,
        event_type="audio_chunk",
    )
    assert session.support_case.district == "Chennai"


def test_silence_twice_hands_over_with_a_phone_number() -> None:
    fsm, session = ConversationFSM(), CitizenSession(session_id="t")
    session.support_case = SupportCase(waiting_for="scheme")
    for _ in range(2):
        turn = fsm.process_turn(
            session,
            "",
            available_packs={},
            guard_result=PolicyGuard().inspect_input(""),
            asr_confidence=0.0,
            event_type="audio_chunk",
        )
    assert turn.response_intent == "support_hand_over"


def test_where_do_i_go_is_answered_even_if_the_model_calls_it_out_of_scope() -> None:
    fsm, session = ConversationFSM(), CitizenSession(session_id="t")
    session.support_case = SupportCase(
        scheme="ration", state="Tamil Nadu", last_paid="2026-10", told="ration_ekyc",
        confirmed=True, done=True,
    )
    turn = fsm.process_turn(
        session,
        "எங்க போகணும்?",
        extraction=ExtractedTurnData(intent="unknown", out_of_scope=True),
        available_packs={}, guard_result=PolicyGuard().inspect_input(""),
    )
    assert turn.response_intent == "support_follow_up"


@pytest.mark.parametrize("said", ["Letter.", "Later", "அப்புறம் பாக்கறேன்"])
def test_later_at_the_aadhaar_page_waits(said: str) -> None:
    case = SupportCase(
        scheme="social_pension", state="Tamil Nadu", last_paid="2026-08", told=NOTHING,
        confirmed=True, waiting_for="aadhaar_page", record_number="hidden",
    )
    assert take_turn(case, said, {}, GUIDE, "en", TODAY).intent == "support_waiting"


def test_sources_for_another_state_are_left_out() -> None:
    for state, shown in (("Bihar", False), ("Tamil Nadu", True)):
        fix = remedy(SupportCase(scheme="ration", state=state), GUIDE, "ration_ekyc", "en", TODAY)
        assert ("ration_order" in fix.source_ids) is shown


def test_a_twelve_digit_pension_number_is_not_called_aadhaar() -> None:
    text, fields = PolicyGuard().redact_pii("330112345678", asked_for_number=True)
    assert "1234" not in text and fields == ["record_number"]
    case = SupportCase(scheme="social_pension", waiting_for="record_number")
    take_turn(case, text, {}, GUIDE, "en", TODAY)
    assert case.record_number == "hidden"


def test_a_bare_pension_is_asked_about_even_if_the_model_picks_one() -> None:
    case = SupportCase()
    model_turn(case, "அம்மாவுக்கு pension வரல", support_scheme="social_pension")
    assert case.scheme is None and case.waiting_for == "pension_scheme"
    model_turn(case, "Widow pension", support_scheme="social_pension")
    assert (case.scheme, case.pension_kind) == ("social_pension", "widow")


# A pensioner with a keypad phone, no order number, no SMS and nobody to read for them.
KEYPAD_CALLS = {
    "en": (
        "My old age pension has not come", "Madurai", "August", "No", "Nobody told me anything",
        "I don't know", "I only have a keypad phone, I cannot read",
    ),
    "ta": (
        "எனக்கு முதியோர் பென்ஷன் வரல", "மதுரை", "ஆகஸ்ட்", "இல்ல", "யாரும் எதுவும் சொல்லல",
        "தெரியல", "என்கிட்ட பட்டன் ஃபோன் தான் இருக்கு",
    ),
    "hi": (
        "मेरी बुढ़ापा पेंशन नहीं आई", "पटना, बिहार", "अगस्त", "नहीं", "किसी ने कुछ नहीं बताया",
        "पता नहीं", "मेरे पास बटन वाला फ़ोन है",
    ),
}
REST = {
    "en": ("Only one account", "I took money last month", "I don't know", "Yes, it is done", "Yes"),
    "ta": ("ஒரே அக்கவுண்ட் தான்", "போன மாசம் பணம் எடுத்தேன்", "தெரியல", "ஆமா, பண்ணிட்டேன்", "ஆமா"),
    "hi": ("एक ही खाता है", "पिछले महीने पैसे निकाले", "पता नहीं", "हाँ, हो गया", "हाँ"),
}
ON_SCREEN = re.compile(r"screen|button|ஸ்கிரீன்|பட்டன|स्क्रीन|बटन|aadhaar site|pgportal", re.IGNORECASE)


@pytest.mark.parametrize("lang", LANGS)
def test_a_keypad_phone_caller_is_never_sent_to_a_screen(lang: str) -> None:
    case, turns = call(*KEYPAD_CALLS[lang], *REST[lang])
    assert case.no_screen and case.confirmed and not case.done
    for turn in turns[len(KEYPAD_CALLS[lang]) - 1 :]:
        assert not ON_SCREEN.search(spoken(turn)), spoken(turn)
    last = spoken(turns[-1])
    assert words.PLACES["taluk_office"][lang] in last
    assert words.PAPERS["passbook"][lang] in last
    assert words.CALL_FROM_THERE[lang] in last
    file = case_file(case, GUIDE, lang, TODAY)
    assert file["proven"] is False and file["open_page"] is None


@pytest.mark.parametrize(
    ("lang", "officer_said", "cause"),
    [
        ("en", "They say my Aadhaar is not linked with the bank", "aadhaar_not_linked"),
        ("en", "They say the record shows me as dead", "recorded_dead"),
        ("en", "They say the name in Aadhaar is different from the bank", "name_mismatch"),
        ("en", "They say Aadhaar is linked", None),
        ("ta", "ஆதார் லிங்க் ஆகலன்னு சொல்றாங்க", "aadhaar_not_linked"),
        ("ta", "நான் இறந்துட்டதா பதிவாகி இருக்காம்", "recorded_dead"),
        ("ta", "ஆதார்ல பேர் வேற மாதிரி இருக்காம்", "name_mismatch"),
        ("ta", "ஆதார் லிங்க் ஆயிருக்குன்னு சொல்றாங்க", None),
        ("hi", "कह रहे हैं आधार बैंक से नहीं जुड़ा है", "aadhaar_not_linked"),
        ("hi", "कह रहे हैं रिकॉर्ड में मृत लिखा है", "recorded_dead"),
    ],
)
def test_the_officers_words_settle_a_keypad_call(
    lang: str, officer_said: str, cause: str | None
) -> None:
    case, turns = call(*KEYPAD_CALLS[lang], *REST[lang], officer_said)
    found = find_reason(case, GUIDE, TODAY)
    assert (found.cause if found else None) == cause, spoken(turns[-1])
    assert not ON_SCREEN.search(spoken(turns[-1])), spoken(turns[-1])


@pytest.mark.parametrize("lang", LANGS)
def test_a_keypad_caller_who_cannot_travel_gets_a_number(lang: str) -> None:
    case = SupportCase(
        scheme="social_pension", state="Tamil Nadu", last_paid="2026-08", told=NOTHING,
        confirmed=True, waiting_for="aadhaar_page", no_screen=True, skipped=["record_number"],
    )
    said = {"en": "I cannot go there", "ta": "என்னால போக முடியாது", "hi": "मैं नहीं जा सकता"}[lang]
    code = {"en": "en", "ta": "ta", "hi": "hi"}[lang]
    turn = take_turn(case, said, {}, GUIDE, code, TODAY)
    assert "1100" in turn.text and not ON_SCREEN.search(turn.text)


@pytest.mark.parametrize(
    ("said", "expected"),
    [
        ("keypad phone", True), ("I don't have a smartphone", True), ("smartphone illa", True),
        ("கீபேட் ஃபோன்", True), ("ஸ்மார்ட்ஃபோன் இல்ல", True), ("स्मार्टफ़ोन नहीं है", True),
        ("I have a smartphone", False), ("என் போன்ல படம் எடுக்கறேன்", False), ("August", False),
    ],
)
def test_which_callers_have_no_screen(said: str, expected: bool) -> None:
    case = SupportCase(scheme="social_pension", state="Tamil Nadu", waiting_for="last_paid")
    take_turn(case, said, {}, GUIDE, "en", TODAY)
    assert case.no_screen is expected
