"""Decides why support stopped, from proof only, and builds the case file.

A reason counts as found when a record, an official message or a direct answer shows it. News and
common patterns only decide what to ask next. The language model never picks the reason.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from app.core import support_cues as cues
from app.core import support_words as words
from app.core.support_guide import NewsItem, SupportGuide
from app.core.tn_districts import district_name
from app.models.session import SupportCase

# The last date in the Tamil Nadu notices for this year's pension scan.
SCAN_DEADLINE = date(2026, 12, 31)

Basis = Literal["record", "photo", "page", "caller_was_told", "calendar", "caller"]


@dataclass(frozen=True, slots=True)
class Finding:
    """The reason, and what it rests on."""

    cause: str
    basis: Basis


def _month(today: date) -> str:
    return f"{today.year}-{today.month:02d}"


def find_reason(case: SupportCase, guide: SupportGuide, today: date) -> Finding | None:
    """Return the proven reason, or None. The strongest proof is looked at first."""
    if case.scheme is None:
        return None
    if case.record:
        return Finding(case.record["cause"], "record")
    if case.told and case.told != cues.NOTHING:
        basis: Basis = "caller_was_told" if case.told_by == "caller" else case.told_by
        return Finding(case.told, basis)
    if _not_due_yet(case, guide, today):
        return Finding("not_due_yet", "calendar")
    if (
        case.answers.get("year_scan") == "not_done"
        and today > SCAN_DEADLINE
        and str(case.last_paid) >= f"{SCAN_DEADLINE.year}-{SCAN_DEADLINE.month:02d}"
    ):
        return Finding("yearly_check", "caller")
    for check, answer in case.answers.items():
        if shown := guide.checks[check].options[answer].shows:
            return Finding(shown, "caller")
    return None


def _not_due_yet(case: SupportCase, guide: SupportGuide, today: date) -> bool:
    if not case.last_paid or case.last_paid == cues.NEVER or case.scheme is None:
        return False
    last_sent = guide.schemes[case.scheme].last_sent
    return case.last_paid >= (last_sent.month if last_sent else _month(today))


def open_causes(case: SupportCase, guide: SupportGuide, today: date) -> list[str]:
    """Return the causes that the answers so far have not ruled out."""
    if case.scheme is None:
        return []
    cleared = {
        cause
        for check, answer in case.answers.items()
        for cause in guide.checks[check].options[answer].clears
    }
    if case.answers.get("year_scan") == "not_done" and today <= SCAN_DEADLINE:
        cleared |= {"yearly_check", "scan_failed"}  # Nobody is stopped for it before the deadline.
    waiting_only = {"not_due_yet", "on_the_way"}
    return [c for c in guide.schemes[case.scheme].causes if c not in cleared | waiting_only]


def next_check(case: SupportCase, guide: SupportGuide, today: date) -> str | None:
    """Return the next proof question that can still change the answer."""
    if case.scheme is None:
        return None
    still_open = set(open_causes(case, guide, today))
    for check_id in guide.schemes[case.scheme].checks:
        answer = case.answers.get(check_id)
        if answer is None:
            options = guide.checks[check_id].options.values()
            if any(o.shows in still_open for o in options if o.shows):
                return check_id
            continue
        follow_up = guide.checks[check_id].options[answer].next
        if follow_up and case.no_screen and guide.checks[follow_up].page:
            continue
        if follow_up and follow_up not in case.answers:
            return follow_up
    return None


def helpline(case: SupportCase, guide: SupportGuide, lang: str) -> str | None:
    """Return the number to call, or None when ours does not work in the caller's state."""
    scheme = guide.schemes[case.scheme or "other"]
    state = case.state or ("Tamil Nadu" if lang == "ta" else None)
    return scheme.phone if scheme.phone_state in (None, state) else None


def ask_for_reason(case: SupportCase, guide: SupportGuide, lang: str) -> str:
    """Say where to get the reason when no page shows it."""
    phone = helpline(case, guide, lang)
    return words.CALL[lang].format(phone=phone) if phone else words.COMPLAIN[lang]


def how_to_be_sure(case: SupportCase, guide: SupportGuide, cause: str, lang: str) -> str:
    """Return the one check that settles `cause`. Without a status page, that is a phone call."""
    scheme = guide.schemes[case.scheme or "other"]
    settle = guide.causes[cause].settle
    if case.no_screen and settle in ("status_page", "aadhaar_page"):
        return words.GO_HERE[lang].format(place=words.PLACES[scheme.desk][lang])
    if settle == "status_page" and scheme.page is None:
        return ask_for_reason(case, guide, lang)
    return words.SETTLE[settle][lang]


def one_visit(case: SupportCase, guide: SupportGuide, left: list[str], lang: str) -> str:
    """Say where to go, what to say and what to take, so one visit settles every open reason."""
    desk = words.PLACES[guide.schemes[case.scheme or "other"].desk][lang]
    take = dict.fromkeys(["aadhaar", *(p for cause in left for p in guide.causes[cause].take)])
    papers = [words.PAPERS[p][lang] for p in take if p != "letter"]
    return " ".join((
        words.VISIT_ONCE[lang].format(place=desk, about=thing_name(case, guide, lang)),
        words.TAKE[lang].format(papers=words.joined(papers, lang)),
        words.CALL_FROM_THERE[lang],
    ))


def matching_news(case: SupportCase, guide: SupportGuide, cause: str) -> NewsItem | None:
    """Return the dated news that explains this cause for this caller."""
    for item in guide.news:
        if (
            item.about == cause
            and case.scheme in item.schemes
            and item.state in (None, case.state)
            and (case.last_paid in (None, cues.NEVER) or cause != "aadhaar_not_linked"
                 or str(case.last_paid) >= "2026-07")
        ):
            return item
    return None


def live_news_about(case: SupportCase, causes: list[str]) -> dict[str, Any] | None:
    """Return a finding from today's web search about one of `causes`, official pages first."""
    matching = [item for item in case.news if item["about"] in causes]
    return next((i for i in matching if i["official"]), matching[0] if matching else None)


def thing_name(case: SupportCase, guide: SupportGuide, lang: str) -> str:
    """What stopped, in the caller's words, such as 'முதியோர் பென்ஷன்'."""
    if case.scheme == "social_pension" and case.pension_kind:
        return words.PENSION_KINDS[case.pension_kind][lang]
    if case.scheme == "other" and case.scheme_name:
        return case.scheme_name
    return guide.schemes[case.scheme or "other"].said[lang]


def last_came(case: SupportCase, lang: str) -> str:
    if case.last_paid is None:
        return ""
    if case.last_paid == cues.NEVER:
        return words.NEVER_CAME[lang]
    return words.LAST_CAME[lang].format(month=words.month_name(case.last_paid, lang))


@dataclass(frozen=True, slots=True)
class Remedy:
    """What to do about one cause, for one caller."""

    why: str
    fix: str
    then: str | None
    also: str | None
    place: str
    take: list[str]
    source_ids: list[str]


def scan_reminder(case: SupportCase, guide: SupportGuide, lang: str, today: date) -> str | None:
    """Return a reminder about the yearly scan if the caller has not done it."""
    if any(guide.checks[c].options[a].also == "do_scan" for c, a in case.answers.items()):
        return words.ALSO_SCAN["before" if today <= SCAN_DEADLINE else "after"][lang]
    return None


def remedy(
    case: SupportCase, guide: SupportGuide, cause_id: str, lang: str, today: date
) -> Remedy:
    """Return the exact fix for `cause_id`, with the scheme's and the state's own steps."""
    scheme = guide.schemes[case.scheme or "other"]
    cause = guide.causes[cause_id]
    special = scheme.fix_for.get(cause_id)
    sources = list(special.sources if special else cause.sources)
    then = None
    if scheme.then and cause_id in scheme.then.causes and case.state == scheme.then.state:
        then = scheme.then.say[lang]
        sources += scheme.then.sources
    sources = [s for s in dict.fromkeys(sources) if guide.sources[s].state in (None, case.state)]
    if not sources and scheme.page:
        sources = [guide.pages[scheme.page].source]
    return Remedy(
        why=(special.why if special and special.why else cause.why)[lang],
        fix=(special.fix if special else cause.fix)[lang],
        then=then,
        also=scan_reminder(case, guide, lang, today),
        place=special.place if special else cause.place,
        take=list(cause.take),
        source_ids=sources,
    )


_BASIS_TEXT: dict[str, dict[str, str]] = {
    "record": {
        "en": "The payment record says: {shown}",
        "ta": "பணம் அனுப்புன ரெக்கார்டுல இருக்கறது: {shown}",
        "hi": "भुगतान रिकॉर्ड में लिखा है: {shown}",
    },
    "photo": {
        "en": "Read from the photo you sent",
        "ta": "நீங்க அனுப்புன ஃபோட்டோல இருந்து படிச்சது",
        "hi": "आपकी भेजी फ़ोटो से पढ़ा गया",
    },
    "page": {
        "en": "You read it out from the official page",
        "ta": "அரசாங்க பேஜ்ல இருந்து நீங்க படிச்சு சொன்னது",
        "hi": "आपने सरकारी पेज से पढ़कर बताया",
    },
    "caller_was_told": {
        "en": "You were told this in an SMS, or at the bank, shop or office",
        "ta": "SMS-ல, பேங்க்ல, கடையில இல்ல ஆபீஸ்ல உங்களுக்கு சொன்னது",
        "hi": "SMS, बैंक, दुकान या दफ़्तर से आपको बताया गया",
    },
    "calendar": {
        "en": "Checked against the date the last payment was sent",
        "ta": "கடைசி பணம் அனுப்புன தேதிய வச்சு பாத்தது",
        "hi": "पिछली किस्त की तारीख़ से मिलाया गया",
    },
    "caller": {
        "en": "Your answer: {shown}",
        "ta": "நீங்க சொன்னது: {shown}",
        "hi": "आपका जवाब: {shown}",
    },
}


def _how_we_know(case: SupportCase, guide: SupportGuide, found: Finding, lang: str) -> str:
    shown = ""
    if found.basis == "record" and case.record:
        shown = case.record["shown"][lang]
    elif found.basis == "caller":
        shown = next(
            option.said[lang]
            for check, answer in case.answers.items()
            if (option := guide.checks[check].options[answer]).said
            and (option.shows == found.cause or option.also == "do_scan")
        )
    return _BASIS_TEXT[found.basis][lang].format(shown=shown)


def _source_rows(guide: SupportGuide, ids: list[str]) -> list[dict[str, Any]]:
    return [guide.sources[i].model_dump() for i in ids]


def facts_heard(case: SupportCase, guide: SupportGuide, lang: str) -> list[str]:
    """Return what the caller's answers established, one short sentence each."""
    said = [guide.checks[check].options[answer].said for check, answer in case.answers.items()]
    return [text[lang] for text in said if text]


def _letter(
    case: SupportCase, guide: SupportGuide, cause: str, place: str, lang: str
) -> str:
    last, reason = last_came(case, lang), words.SHORT_CAUSE[cause][lang]
    if lang == "ta":
        reason = words.LETTER_CAUSE_TA[cause]
        if case.last_paid == cues.NEVER:
            last = words.LETTER_NEVER_CAME_TA
        elif case.last_paid:
            last = words.LETTER_LAST_CAME_TA.format(month=words.month_name(case.last_paid, "ta"))
    asks = "bank" if place == "bank" else "ration" if case.scheme == "ration" else "office"
    return words.LETTER[lang].format(
        to=words.PLACES[place][lang],
        scheme=thing_name(case, guide, lang),
        last=last,
        reason=reason,
        request=words.LETTER_REQUEST[asks][lang],
        number=guide.schemes[case.scheme or "other"].number[lang],
    )


def place_name(case: SupportCase, lang: str) -> str:
    """Return the district, or else the state, in the caller's language."""
    if case.district and cues.find_district(case.district):
        return district_name(case.district, lang)
    return case.district or (cues.state_name(case.state, lang) if case.state else "")


def case_file(case: SupportCase, guide: SupportGuide, lang: str, today: date) -> dict[str, Any]:
    """Return everything the screen shows, whether or not the reason is proven yet."""
    scheme = guide.schemes[case.scheme or "other"]
    found = find_reason(case, guide, today)
    file: dict[str, Any] = {
        "scheme": case.scheme_name or scheme.names[lang],
        "about": thing_name(case, guide, lang),
        "place": place_name(case, lang),
        "last_came": last_came(case, lang),
        "record": (
            {"number": case.record_number, "shown": case.record["shown"][lang], "practice": True}
            if case.record
            else None
        ),
        "facts": facts_heard(case, guide, lang),
        "phone": helpline(case, guide, lang),
        "notice": words.NOTICE[lang],
        "live_news": [{**item, "text": item["text"][lang]} for item in case.news],
        "checked_on": guide.checked_on,
    }
    if found is None:
        left = open_causes(case, guide, today)[:3]
        asks_aadhaar_page = bool(left) and guide.causes[left[0]].settle == "aadhaar_page"
        page_id = "aadhaar_bank" if asks_aadhaar_page else scheme.page
        if case.no_screen:
            page_id = None
        file.update(
            proven=False,
            open_page=guide.pages[page_id].model_dump() if page_id else None,
            still_possible=[
                {
                    "reason": words.SHORT_CAUSE[c][lang],
                    "how_to_be_sure": how_to_be_sure(case, guide, c, lang),
                    "fix": remedy(case, guide, c, lang, today).fix,
                }
                for c in left
            ],
        )
        return file

    fix = remedy(case, guide, found.cause, lang, today)
    news = matching_news(case, guide, found.cause)
    goes_somewhere = fix.place != "nowhere"
    file.update(
        proven=True,
        cause=found.cause,
        basis=found.basis,
        reason=fix.why,
        how_we_know=_how_we_know(case, guide, found, lang),
        fix=[step for step in (fix.fix, fix.then, fix.also) if step],
        where_to_go=words.PLACES[fix.place][lang],
        take_with_you=[words.PAPERS[p][lang] for p in fix.take],
        news=(
            {"text": news.say[lang], "sources": _source_rows(guide, news.sources)} if news else None
        ),
        sources=_source_rows(guide, fix.source_ids),
        letter=(
            _letter(case, guide, found.cause, fix.place, lang) if goes_somewhere else None
        ),
    )
    return file
