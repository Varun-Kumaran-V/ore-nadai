"""The caller never picks a language, so each turn's words must be enough."""

import pytest

from app.core.language import detect_language, reply_language
from app.core.tn_districts import DISTRICTS, district_name, find_district


@pytest.mark.parametrize(
    ("current", "words", "expected"),
    [
        ("tanglish", "அம்மாவுக்கு பென்ஷன் வரல", "tanglish"),
        ("tanglish", "माँ की पेंशन नहीं आ रही", "hinglish"),
        ("tanglish", "My mother's pension has stopped", "en"),
        ("hinglish", "amma ku pension varala", "tanglish"),
        ("tanglish", "papa ka pension band ho gaya hai", "hinglish"),
        # English words inside a Tamil or Hindi sentence do not change the language.
        ("tanglish", "record-ல dead-னு இருக்கு", "tanglish"),
        ("hinglish", "bank account में problem है", "hinglish"),
        # Too little to go on, so the call stays in the language it was in.
        ("tanglish", "Madurai", "tanglish"),
        ("hinglish", "yes", "hinglish"),
        ("en", "9 months", "en"),
        ("hinglish", "", "hinglish"),
    ],
)
def test_language_follows_the_words(current: str, words: str, expected: str) -> None:
    assert detect_language(words, current) == expected


def test_reply_language_codes() -> None:
    assert [reply_language(c) for c in ("tanglish", "ta", "hinglish", "hi", "en")] == [
        "ta",
        "ta",
        "hi",
        "hi",
        "en",
    ]


def test_every_district_is_recognised_in_all_three_scripts() -> None:
    assert len(DISTRICTS) == 38
    for name in DISTRICTS:
        for lang in ("ta", "hi", "en"):
            assert find_district(district_name(name, lang)) == name
