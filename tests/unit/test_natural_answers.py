"""Everyday answers must be understood without the language model, and never as the opposite."""

import json
from datetime import date
from pathlib import Path

import pytest

from app.core import support_cues as cues
from app.core import support_words as words
from app.core.fsm import ConversationFSM, ExtractedTurnData
from app.core.policy_guard import PolicyGuard
from app.core.support_guide import get_guide
from app.core.support_talk import take_turn
from app.models.session import CitizenSession, SupportCase

GUIDE = get_guide()
TODAY = date(2026, 12, 26)
ANSWERS = json.loads(
    Path(__file__).with_name("natural_answers.json").read_text(encoding="utf-8")
)["answers"]


@pytest.mark.parametrize(
    ("check", "answer", "said"),
    [(c, a, s) for c, options in ANSWERS.items() for a, all_said in options.items() for s in all_said],
)
def test_everyday_answer(check: str, answer: str, said: str) -> None:
    assert cues.find_answer(check, said, TODAY) == answer


@pytest.mark.parametrize("said", ["தப்பா இருக்கு", "அது தப்பு", "that's wrong", "ठीक नहीं", "சரி இல்ல"])
def test_a_no_to_the_summary(said: str) -> None:
    assert cues.NO.search(said)


@pytest.mark.parametrize("said", ["वहाँ", "कहाँ जाना है", "पिताजी"])
def test_yes_inside_a_longer_word_does_not_count(said: str) -> None:
    assert not cues.YES.search(said)


@pytest.mark.parametrize(
    ("said", "month"),
    [("last year October", "2025-10"), ("போன வருஷம் அக்டோபர்", "2025-10"), ("ஆகஸ்ட்", "2026-08")],
)
def test_last_year_is_not_this_year(said: str, month: str) -> None:
    assert cues.find_last_paid(said, TODAY, asked=True) == month


def test_correcting_an_answer_does_not_change_the_last_payment() -> None:
    case = SupportCase(scheme="epfo", last_paid="2026-11", told="nothing", waiting_for="confirm")
    case.answers = {"life_certificate": "older"}
    take_turn(case, "No, the life certificate was given in October", {}, GUIDE, "en", TODAY)
    assert (case.last_paid, case.answers["life_certificate"]) == ("2026-11", "within_year")


def test_taking_back_a_reason_the_caller_gave() -> None:
    case = SupportCase(
        scheme="social_pension", state="Tamil Nadu", district="Madurai", last_paid="2026-08",
        told="aadhaar_not_linked", waiting_for="confirm",
    )
    turn = take_turn(case, "இல்ல, ஆதார் லிங்க் ஆயிருக்கு", {}, GUIDE, "tanglish", TODAY)
    assert case.answers == {"aadhaar_link": "linked"}
    assert turn.intent == "support_question"


def test_an_unproven_case_still_warns_about_this_years_scan() -> None:
    case = SupportCase(
        scheme="social_pension", state="Tamil Nadu", last_paid="2026-08", told="nothing",
        waiting_for="confirm", skipped=["record_number"],
    )
    case.answers = {
        "aadhaar_link": "linked", "other_account": "only_one", "account_used": "recent",
        "names": "same", "year_scan": "not_done",
    }
    turn = take_turn(case, "ஆமா", {}, GUIDE, "tanglish", TODAY)
    assert turn.intent == "support_needs_proof"
    assert words.ALSO_SCAN["before"]["ta"] in turn.text


def test_a_clear_answer_after_the_hand_over_picks_the_call_up_again() -> None:
    fsm, session = ConversationFSM(), CitizenSession(session_id="x")
    said = ["பென்ஷன் வரல", "ம்ம்", "என்னது", "ஹலோ", "முதியோர் பென்ஷன்"]
    intents = [
        fsm.process_turn(
            session,
            text,
            extraction=ExtractedTurnData(),
            available_packs={},
            guard_result=PolicyGuard().inspect_input(text),
        ).response_intent
        for text in said
    ]
    assert intents[2:] == ["support_hand_over", "support_hand_over", "support_question"]
    assert session.support_case is not None
    assert session.support_case.waiting_for == "place"


def test_the_month_given_when_asked_for_the_place_is_kept() -> None:
    case = SupportCase(scheme="ration", waiting_for="place")
    take_turn(case, "जुलाई में मिला था", {}, GUIDE, "hinglish", TODAY)
    assert case.last_paid == "2026-07"


@pytest.mark.parametrize(
    ("said", "number"),
    [
        ("நாலு ஒண்ணு பூஜ்ஜியம் ஒண்ணு", "4101"),
        ("நம்பர் ஃபோர் ஒன் ஜீரோ ஒன்", "4101"),
        ("four one zero one", "4101"),
        ("naalu onnu poojiyam onnu dhan", "4101"),
        ("पाँच दो शून्य एक", "5201"),
        ("फाइव टू ज़ीरो वन", "5201"),
        ("double four one two", "4412"),
        ("4 1 0 1", "4101"),
        ("4101", "4101"),
        ("ரெண்டு மாசமா வரல", None),
    ],
)
def test_a_number_read_out_digit_by_digit(said: str, number: str | None) -> None:
    case = SupportCase(scheme="social_pension", waiting_for="record_number")
    take_turn(case, said, {}, GUIDE, "tanglish", TODAY)
    assert case.record_number == number


def test_a_long_number_read_out_in_words_is_not_kept() -> None:
    case = SupportCase(scheme="social_pension", waiting_for="record_number")
    take_turn(case, "ஒண்ணு ரெண்டு மூணு நாலு அஞ்சு ஆறு ஏழு எட்டு ஒண்ணு ரெண்டு", {}, GUIDE, "tanglish", TODAY)
    assert case.record_number == "hidden"
