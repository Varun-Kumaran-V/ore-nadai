"""The spoken side of a support case: short questions, one summary, then the reason and the fix."""

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.core import support_cues as cues
from app.core import support_words as words
from app.core.language import reply_language
from app.core.support_case import (
    ask_for_reason,
    case_file,
    facts_heard,
    find_reason,
    helpline,
    how_to_be_sure,
    last_came,
    live_news_about,
    matching_news,
    next_check,
    one_visit,
    open_causes,
    place_name,
    remedy,
    scan_reminder,
    thing_name,
)
from app.core.support_guide import SupportGuide
from app.models.session import FSMState, SupportCase

# These answer "how do I do the yearly scan", so the last payment month does not matter.
_SCAN_CAUSES = {"yearly_check", "scan_failed", "life_certificate"}
_HINDI_ENDING = {"ration": "का", "other": "का", "kmut": "के"}


@dataclass(slots=True)
class CaseTurn:
    """One reply in a support case."""

    text: str
    intent: str
    state: FSMState
    reason: str
    result: dict[str, Any] | None = field(default=None)


def waiting_for(case: SupportCase | None) -> str | None:
    """Return the question the caller is answering now."""
    return case.waiting_for if case and not case.done else None


def question_note(slot: str | None, guide: SupportGuide) -> str:
    """Tell the language model which question was just asked and which answers it may return."""
    if slot is None:
        return ""
    if slot in guide.checks:
        check = guide.checks[slot]
        options = "; ".join(f"'{name}' = {o.meaning}" for name, o in check.options.items())
        return (
            f"The caller was just asked: \"{check.ask['en']}\" Emit a slot named 'answer' with one "
            f"of these values: {options}. Leave it out if the reply does not answer the question. "
        )
    if slot in words.ASK:
        return f"The caller was just asked: \"{words.ASK[slot]['en']}\" "
    if slot == "confirm":
        return (
            "The caller was just read a summary and asked if it is right. Set is_confirmation or "
            "is_denial, and emit only the slots the caller corrects. "
        )
    return ""


def take_turn(
    case: SupportCase,
    utterance: str,
    slots: dict[str, Any],
    guide: SupportGuide,
    language: str = "tanglish",
    today: date | None = None,
    *,
    agrees: bool = False,
    disagrees: bool = False,
) -> CaseTurn:
    """Take in one thing the caller said or photographed and return the next reply.

    `agrees` and `disagrees` are the language model's reading of a yes or a no.
    """
    lang = reply_language(language)
    today = today or date.today()
    asked = case.waiting_for
    # The model marks "I don't know" with a dict. The caller's own words already say that.
    slots = {
        name: value
        for name, value in slots.items()
        if name == "photo" or isinstance(value, str | bool | int | float)
    }
    case.turns += 1
    before = case.model_dump(exclude={"turns", "unclear_turns", "news"})
    photo_note = ""
    if photo := slots.get("photo"):
        photo_note = _look_at_photo(case, photo, guide, lang)
    else:
        _listen(case, utterance, slots, guide, today)
    heard = case.model_dump(exclude={"turns", "unclear_turns", "news"}) != before

    if photo and not heard:
        return _ask(case, asked or _next_step(case, guide, today), guide, lang, photo_note)
    if asked in ("confirm", "what_to_change"):
        said_no = disagrees if agrees != disagrees else bool(cues.NO.search(utterance))
        said_yes = not said_no and (agrees or bool(cues.YES.search(utterance)))
        if not disagrees and _repeats_reason(case, utterance, guide):
            said_yes, said_no = True, False
        return _after_summary(case, asked, heard, said_yes, said_no, guide, lang, today)
    put_off = not heard or case.answers.get(asked or "") == "later"
    if asked and put_off and case.confirmed and _will_look(utterance):
        return _wait(case, guide, lang)
    if asked == "record_number" and not heard and cues.YES.search(utterance):
        return CaseTurn(
            text=words.SAY_NUMBER[lang],
            intent="support_question",
            state=FSMState.SLOT_FILL,
            reason="Caller has the number and has not said it yet",
        )
    if asked and not heard:
        case.unclear_turns += 1
        can_skip = case.scheme is not None and not case.confirmed
        if case.unclear_turns >= 2 and can_skip and case.unclear_turns < 3:
            _skip(case, asked, guide)
        elif case.unclear_turns >= 2 and case.confirmed:
            return _wait(case, guide, lang)
        elif case.unclear_turns >= 2:
            return _hand_over(case, guide, lang)
        else:
            return _ask(case, asked, guide, lang, words.NOT_CLEAR[lang])
    elif heard:
        case.unclear_turns = 0

    if case.confirmed:
        return _finish(case, guide, lang, today)
    step = _next_step(case, guide, today)
    if step == "confirm":
        return _summarise(case, guide, lang)
    if photo_note:
        prefix = photo_note
    elif case.turns == 1:
        prefix = words.OPENER[lang]
    else:
        heard_words = words.HEARD[lang]
        prefix = heard_words[case.turns % len(heard_words)]
    return _ask(case, step, guide, lang, prefix)


def reopen(case: SupportCase) -> None:
    """Carry on after a hand-over. One more turn we cannot follow hands over again."""
    case.done = case.handed_over = False
    case.unclear_turns = 2


def asks_about_result(utterance: str) -> bool:
    """True for "where do I go?", "what do I take?" and "thank you"."""
    asked = (cues.WHERE, cues.WHAT_TO_TAKE, cues.THANKS)
    return any(pattern.search(utterance) for pattern in asked)


def answer_after(case: SupportCase, utterance: str, guide: SupportGuide, language: str) -> CaseTurn:
    """Answer a question about a case that already has its result, such as "where do I go?"."""
    lang = reply_language(language)
    found = find_reason(case, guide, date.today())
    if found is None:
        return _hand_over(case, guide, lang)
    fix = remedy(case, guide, found.cause, lang, date.today())
    papers = [words.PAPERS[p][lang] for p in fix.take if p != "letter"]
    take = words.TAKE[lang].format(papers=words.joined(papers, lang)) if papers else ""
    if cues.THANKS.search(utterance):
        parts = [words.GOODBYE[lang]]
    elif cues.WHERE.search(utterance) or cues.WHAT_TO_TAKE.search(utterance):
        place = words.PLACES[fix.place][lang]
        end = "।" if lang == "hi" else "."
        go = f"{place}{end}" if fix.place == "nowhere" else words.GO_HERE[lang].format(place=place)
        parts = [go, take]
    else:
        parts = [step for step in (fix.fix, fix.then, fix.also) if step]
        parts.append(take)
    return CaseTurn(
        text=" ".join(part for part in parts if part),
        intent="support_follow_up",
        state=FSMState.COMPLETE,
        reason="Question about a finished support case",
        result=case_file(case, guide, lang, date.today()),
    )


# --- Listening -----------------------------------------------------------------------------


def _listen(
    case: SupportCase, utterance: str, slots: dict[str, Any], guide: SupportGuide, today: date
) -> None:
    """Keep every fact in this turn, whether or not it was asked for."""
    asked = case.waiting_for
    unsure = bool(cues.UNSURE.search(utterance))

    asked_for_page = asked in ("status_page", "aadhaar_page", "proof") or case.confirmed
    if not case.no_screen and cues.cannot_open_a_page(utterance, asked_for_page=asked_for_page):
        case.no_screen = True
        if asked_for_page:
            return  # They told us about the phone, not what the page says.

    # Someone named later, as in "my mother gets it too", is not the person the case is about.
    if case.person in ("self", "other") or asked in ("confirm", "what_to_change"):
        person = slots.get("person") or cues.first(utterance, cues.PEOPLE)
        if person in cues.PEOPLE:
            case.person = person
    _listen_for_scheme(case, utterance, slots, guide, unsure)
    if case.scheme is None:
        # Keep a reason given before the scheme is known.
        case.told = case.told or cues.find_told_unasked(utterance, list(guide.causes))
        return
    if case.no_screen and case.confirmed:
        _listen_to_the_office(case, utterance, slots, guide, today)
        return
    if case.told and case.told not in [*guide.schemes[case.scheme].causes, cues.NOTHING]:
        case.told = None

    correcting = asked in ("confirm", "what_to_change")
    if correcting and _listen_for_corrected_answer(case, utterance, guide, today):
        return

    state, district = cues.find_place(utterance)
    state = state or _text(slots.get("residency_state"))
    district = district or _text(slots.get("district"))
    if (state or district) and (asked == "place" or case.state is None or correcting):
        case.state, case.district = state or case.state, district or case.district
        if case.district and cues.find_district(case.district):
            case.state = "Tamil Nadu"
    elif asked == "place" and unsure:
        _skip(case, "place", guide)

    # "I used the account last month" is not about the last payment.
    last_paid = None
    if asked == "last_paid" or correcting or (case.last_paid is None and asked not in guide.checks):
        # A bare month also counts when we asked for the place, because the last payment comes next.
        month_is_enough = correcting or asked in ("last_paid", "place")
        last_paid = cues.find_last_paid(utterance, today, asked=month_is_enough)
        last_paid = last_paid or _month_slot(slots.get("last_paid_month"))
    if last_paid:
        case.last_paid = last_paid
    elif asked == "last_paid" and (unsure or cues.NO.search(utterance)):
        _skip(case, "last_paid", guide)

    if asked == "record_number":
        _listen_for_number(case, utterance, guide)
    if asked in guide.checks and _listen_for_answer(case, asked, utterance, slots, guide, today):
        return
    _listen_for_told(case, utterance, slots, guide)


def _look_at_photo(
    case: SupportCase, photo: dict[str, Any], guide: SupportGuide, lang: str
) -> str:
    """Take the status out of a photo. Return what to say when it did not settle anything."""
    if not photo["readable"]:
        return words.PHOTO_NOT_READ[lang]
    if case.scheme is None and photo["scheme"] in guide.schemes:
        case.scheme = photo["scheme"]
        case.state = guide.schemes[case.scheme].state or case.state
    if last_paid := _month_slot(photo["last_paid_month"]):
        case.last_paid = last_paid
    if case.waiting_for == "aadhaar_page" and photo["aadhaar_bank"] != "not_shown":
        linked = photo["aadhaar_bank"] == "linked"
        case.answers["aadhaar_page"] = "active" if linked else "inactive"
        return ""
    if case.scheme and photo["cause"] in guide.schemes[case.scheme].causes:
        case.told, case.told_by = photo["cause"], "photo"
        return ""
    if case.waiting_for in ("status_page", "told"):
        _skip(case, case.waiting_for, guide)
    return words.PHOTO_NO_REASON[lang]


def _listen_for_scheme(
    case: SupportCase, utterance: str, slots: dict[str, Any], guide: SupportGuide, unsure: bool
) -> None:
    kind = slots.get("pension_type") or cues.first(utterance, cues.PENSION_KINDS)
    if kind in words.PENSION_KINDS:
        case.pension_kind = kind
    asking = case.waiting_for in ("scheme", "pension_scheme")
    if case.scheme is not None and case.waiting_for not in ("confirm", "what_to_change"):
        return
    named = cues.find_scheme(utterance)
    from_model = slots.get("support_scheme")
    # A bare "pension" can be one of several, so we ask, whatever the model makes of it.
    only_pension = bool(cues.IS_PENSION.search(utterance)) and not asking
    if named is None and from_model in guide.schemes and not only_pension:
        named = from_model
    if named is None and case.scheme is None:
        if case.waiting_for == "pension_scheme" and (unsure or cues.NO.search(utterance)):
            named = "social_pension"
        elif cues.IS_PENSION.search(utterance):
            case.skipped = list(dict.fromkeys([*case.skipped, "scheme"]))  # It is a pension.
        elif cues.names_other_scheme(utterance) or (asking and unsure):
            named = "other"
    if named == "other" and (name := _scheme_name(slots.get("scheme_name"))):
        case.scheme_name = name
    if named and named != case.scheme:
        changed = case.scheme is not None
        case.scheme = named
        case.state = guide.schemes[named].state or case.state
        if changed:
            case.answers, case.told, case.record = {}, None, None


def _listen_for_number(case: SupportCase, utterance: str, guide: SupportGuide) -> None:
    # The caller types a long number on the official page, so we only note that they have one.
    digits = cues.join_spoken_digits(utterance)
    long_number = cues.gave_long_number(digits)
    number = "hidden" if long_number else cues.find_record_number(digits)
    if number is None:
        if cues.NO.search(utterance) or cues.UNSURE.search(utterance):
            _skip(case, "record_number", guide)
        return
    case.record_number = number
    record = guide.practice.get(number)
    if record and record.scheme == case.scheme:
        case.record = record.model_dump()
        if case.last_paid is None:
            case.last_paid = record.last_paid


def _listen_for_told(
    case: SupportCase, utterance: str, slots: dict[str, Any], guide: SupportGuide
) -> None:
    """Pick up a reason the caller was told, or that they read out from an official page."""
    asked = case.waiting_for
    causes = guide.schemes[case.scheme or "other"].causes
    told = None
    if asked in ("told", "status_page") or case.confirmed:
        from_model = slots.get("told_reason")
        told = from_model if from_model in causes else None
        told = told or cues.find_told(utterance, case.scheme or "other", causes)
        if told:
            case.told_by = "caller" if asked == "told" or case.no_screen else "page"
        elif asked == "told" and (cues.told_nothing(utterance) or cues.gives_no_reason(utterance)):
            told = cues.NOTHING
        elif asked == "status_page" and cues.wants_to_wait(utterance):
            _skip(case, "status_page", guide)
    else:
        # The model once took "they refused" for a reason, so here only clear words count.
        told = cues.find_told_unasked(utterance, causes)
    if told:
        case.told = told


def _listen_to_the_office(
    case: SupportCase, utterance: str, slots: dict[str, Any], guide: SupportGuide, today: date
) -> None:
    """Take in what the officer told a caller who cannot open a page."""
    causes = guide.schemes[case.scheme or "other"].causes
    others = [cause for cause in causes if cause != "aadhaar_not_linked"]
    from_model = slots.get("told_reason")
    told = from_model if from_model in causes else None
    told = told or cues.find_told(utterance, case.scheme or "other", others)
    if told is None and "aadhaar_not_linked" in causes and cues.speaks_of_aadhaar_link(utterance):
        # "It is linked" also names the link, so the yes or the no decides.
        link = cues.find_answer("aadhaar_link", utterance, today)
        if link == "linked":
            case.answers["aadhaar_link"] = link
        told = "aadhaar_not_linked" if link == "not_linked" else None
    if told:
        case.told, case.told_by = told, "caller"


def _listen_for_corrected_answer(
    case: SupportCase, utterance: str, guide: SupportGuide, today: date
) -> bool:
    """Change one answer after the summary, as in "no, the Aadhaar is linked"."""
    was_told = [
        check
        for check in guide.schemes[case.scheme or "other"].checks
        if case.told in {option.shows for option in guide.checks[check].options.values()} - {None}
    ]
    corrected = cues.find_corrected_answer([*case.answers, *was_told], utterance, today)
    if corrected is None:
        return False
    check, answer = corrected
    if check in was_told and guide.checks[check].options[answer].shows != case.told:
        case.told = cues.NOTHING
    case.answers[check] = answer
    return True


def _listen_for_answer(
    case: SupportCase,
    check_id: str,
    utterance: str,
    slots: dict[str, Any],
    guide: SupportGuide,
    today: date,
) -> bool:
    """Note the answer to a proof question. Return whether there was one."""
    check = guide.checks[check_id]
    answer = slots.get("answer")
    if isinstance(answer, bool):
        answer = "yes" if answer else "no"
    if answer not in check.options:
        answer = None
    split = check.number_split
    if split and (number := cues.number_in(utterance)) is not None:
        answer = split.over if number > split.above else split.within
    answer = answer or cues.find_answer(check_id, utterance, today)
    if answer:
        case.answers[check_id] = answer
    return answer is not None


def _scheme_name(value: Any) -> str | None:
    """Keep a scheme name, and nothing that could be a person's number."""
    name = _text(value)
    return name if name and len(name) <= 60 and not any(c.isdigit() for c in name) else None


def _text(value: Any) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _month_slot(value: Any) -> str | None:
    if value == cues.NEVER:
        return cues.NEVER
    if isinstance(value, str) and len(value) == 7 and value[4] == "-" and value[5:].isdigit():
        return value if 1 <= int(value[5:]) <= 12 and value[:4].isdigit() else None
    return None


def _skip(case: SupportCase, slot: str, guide: SupportGuide) -> None:
    """Move on without an answer. The case file then says what is still open."""
    if slot in guide.checks:
        options = guide.checks[slot].options
        case.answers[slot] = "later" if "later" in options else "not_sure"
    elif slot == "told":
        case.told = cues.NOTHING
    elif slot not in case.skipped:
        case.skipped.append(slot)


# --- Speaking ------------------------------------------------------------------------------


def _next_step(case: SupportCase, guide: SupportGuide, today: date) -> str:
    """Return the next question, or 'confirm' once the reason is proven or nothing is left to ask."""
    if case.scheme is None:
        return "pension_scheme" if "scheme" in case.skipped else "scheme"
    scheme = guide.schemes[case.scheme]
    found = find_reason(case, guide, today)
    if scheme.needs_place and case.state is None and "place" not in case.skipped:
        return "place"
    if found and found.cause in _SCAN_CAUSES:
        return "confirm"
    if case.last_paid is None and "last_paid" not in case.skipped:
        return "last_paid"
    if found:
        return "confirm"
    if scheme.page and "record_number" not in case.skipped:
        if case.record_number is None:
            return "record_number"
        if "status_page" not in case.skipped and not case.no_screen:
            return "status_page"
    if case.told is None:
        return "told"
    return next_check(case, guide, today) or "confirm"


def _ask(case: SupportCase, slot: str, guide: SupportGuide, lang: str, prefix: str) -> CaseTurn:
    case.waiting_for = slot
    if slot in guide.checks:
        question = guide.checks[slot].ask[lang]
        if slot == "aadhaar_link" and (news := matching_news(case, guide, "aadhaar_not_linked")):
            question = f"{news.say[lang]} {question}"
    else:
        wording = words.ASK_RATION.get(slot) if case.scheme == "ration" else None
        question = (wording or words.ASK[slot])[lang]
        if case.scheme:
            question = question.format(number=guide.schemes[case.scheme].number[lang])
    page = None
    if slot in guide.checks and guide.checks[slot].page:
        page = guide.pages[str(guide.checks[slot].page)]
    elif slot == "status_page" and case.scheme:
        page = guide.pages[str(guide.schemes[case.scheme].page)]
    return CaseTurn(
        text=f"{prefix} {question}".strip(),
        intent="support_question",
        state=FSMState.SLOT_FILL,
        reason=f"Support case asked '{slot}'",
        result={"open_page": page.model_dump()} if page else None,
    )


def _whose(case: SupportCase, lang: str) -> str:
    whose = words.PEOPLE[case.person][lang]
    if lang == "hi" and case.scheme in _HINDI_ENDING:
        whose = whose.removesuffix("की") + _HINDI_ENDING[case.scheme]
    return whose


def _summarise(case: SupportCase, guide: SupportGuide, lang: str) -> CaseTurn:
    """Say everything back once, just before the answer."""
    case.waiting_for = "confirm"
    about = f"{_whose(case, lang)} {thing_name(case, guide, lang)}"
    place = place_name(case, lang) if guide.schemes[case.scheme or "other"].needs_place else ""
    end = "।" if lang == "hi" else "."
    parts = [words.SUMMARY_START[lang], f"{about}, {place}{end}" if place else f"{about}{end}"]
    if came := last_came(case, lang):
        parts.append(came)
    if case.record:
        parts.append(words.RECORD_SAYS[lang].format(number=case.record_number))
    elif case.told and case.told != cues.NOTHING:
        parts.append(words.TOLD_THAT[lang].format(meaning=words.SHORT_CAUSE[case.told][lang]))
    for fact in facts_heard(case, guide, lang):
        parts.append(f"{fact if fact.startswith('e-') else fact[:1].upper() + fact[1:]}{end}")
    parts.append(words.SUMMARY_END[lang])
    return CaseTurn(
        text=" ".join(parts),
        intent="support_confirm",
        state=FSMState.CONFIRM,
        reason="Support case summary read back once",
    )


def _after_summary(
    case: SupportCase,
    asked: str,
    heard: bool,
    said_yes: bool,
    said_no: bool,
    guide: SupportGuide,
    lang: str,
    today: date,
) -> CaseTurn:
    if heard:
        step = _next_step(case, guide, today)
        case.unclear_turns = 0
        if step == "confirm":
            return _summarise(case, guide, lang)
        return _ask(case, step, guide, lang, words.HEARD[lang][0])
    if asked == "confirm" and said_no:
        return _ask(case, "what_to_change", guide, lang, "")
    if asked == "confirm" and said_yes:
        case.confirmed = True
        return _finish(case, guide, lang, today)
    case.unclear_turns += 1
    if case.unclear_turns >= 2:
        return _hand_over(case, guide, lang)
    if asked == "confirm":
        return _summarise(case, guide, lang)
    return _ask(case, asked, guide, lang, words.NOT_CLEAR[lang])


def _finish(case: SupportCase, guide: SupportGuide, lang: str, today: date) -> CaseTurn:
    """Give the reason and the fix, or say what proof is still missing."""
    found = find_reason(case, guide, today)
    file = case_file(case, guide, lang, today)
    if found is None:
        left = open_causes(case, guide, today)[:3]
        case.waiting_for = _proof_question(case, guide, left)
        not_proven = words.NOT_PROVEN[lang].format(
            left=words.joined([words.SHORT_CAUSE[c][lang] for c in left], lang, "or")
        )
        if case.no_screen:
            parts = [
                not_proven if left else words.NOTHING_LEFT[lang],
                one_visit(case, guide, left, lang),
                scan_reminder(case, guide, lang, today) or "",
            ]
        elif left:
            live = live_news_about(case, left)
            parts = [
                not_proven,
                f"{words.LOOKED_UP[lang]} {live['text'][lang]}" if live else "",
                how_to_be_sure(case, guide, left[0], lang),
                words.THEN_CALL_BACK[lang],
                scan_reminder(case, guide, lang, today) or "",
            ]
        else:
            parts = [words.NOTHING_LEFT[lang], ask_for_reason(case, guide, lang)]
        return CaseTurn(
            text=" ".join(part for part in parts if part),
            intent="support_needs_proof",
            state=FSMState.MOCK_FORM_OR_REFERRAL,
            reason="Support case not proven, one check asked for",
            result=file,
        )

    case.waiting_for, case.done = None, True
    fix = remedy(case, guide, found.cause, lang, today)
    parts = [words.FOUND[lang]]
    news = matching_news(case, guide, found.cause)
    if news and not set(news.sources) <= set(fix.source_ids):
        parts.append(news.say[lang])
    elif not news and (live := live_news_about(case, [found.cause])):
        parts.append(f"{words.LOOKED_UP[lang]} {live['text'][lang]}")
    parts += [step for step in (fix.why, fix.fix, fix.then, fix.also) if step]
    papers = [words.PAPERS[p][lang] for p in fix.take if p != "letter"]
    if papers:
        parts.append(words.TAKE[lang].format(papers=words.joined(papers, lang)))
    if file["letter"] and not case.no_screen:
        parts.append(words.LETTER_READY[lang])
    return CaseTurn(
        text=" ".join(parts),
        intent="support_result",
        state=FSMState.COMPLETE,
        reason=f"Support case reason: {found.cause} (from {found.basis})",
        result=file,
    )


def _proof_question(case: SupportCase, guide: SupportGuide, left: list[str]) -> str:
    """Return the question that the next proof answers, so "it says Active" is understood."""
    settle = guide.causes[left[0]].settle if left else ""
    checks = {
        "aadhaar_page": ["aadhaar_page"],
        "passbook": ["account_used"],
        "compare_names": ["names"],
        "ask_scan": ["year_scan", "life_certificate"],
    }.get(settle, [])
    known = [*guide.schemes[case.scheme or "other"].checks, "aadhaar_page"]
    return next((check for check in checks if check in known), "proof")


def _repeats_reason(case: SupportCase, utterance: str, guide: SupportGuide) -> bool:
    """True for "they said e-KYC is not done" after a summary that says so."""
    if case.told in (None, cues.NOTHING) or cues.OPENS_WITH_NO.search(utterance):
        return False
    causes = guide.schemes[case.scheme or "other"].causes
    return cues.find_told(utterance, case.scheme or "other", causes) == case.told


def _wait(case: SupportCase, guide: SupportGuide, lang: str) -> CaseTurn:
    text = words.WAITING[lang]
    if case.no_screen:
        phone = helpline(case, guide, lang)
        cannot_travel = words.CANNOT_TRAVEL[lang].format(phone=phone) if phone else ""
        text = f"{words.CALL_FROM_THERE[lang]} {cannot_travel}".strip()
    return CaseTurn(
        text=text,
        intent="support_waiting",
        state=FSMState.MOCK_FORM_OR_REFERRAL,
        reason="Caller will check and come back",
    )


def _will_look(utterance: str) -> bool:
    return bool(
        cues.wants_to_wait(utterance) or cues.YES.search(utterance) or cues.THANKS.search(utterance)
    )


def _hand_over(case: SupportCase, guide: SupportGuide, lang: str) -> CaseTurn:
    case.done = case.handed_over = True
    phone = helpline(case, guide, lang)
    text = words.HAND_OVER[lang].format(phone=phone) if phone else words.HAND_OVER_NO_PHONE[lang]
    return CaseTurn(
        text=text,
        intent="support_hand_over",
        state=FSMState.ESCALATE,
        reason="Two unclear turns in a support case",
    )
