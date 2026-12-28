"""Loads the support guide: schemes, stop reasons, proof questions, dated news and sources.

Everything the assistant can say about a rule lives in `service_packs/support/*.json`, with the
source next to it. Changing a fix means changing the file, not the code.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.config import get_settings

Text = dict[str, str]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(_Strict):
    name: str
    url: str
    official: bool
    state: str | None = None  # Set when the page speaks for one state only.
    published: str | None = None


class Page(_Strict):
    url: str
    asks_for: Text
    source: str


class NewsItem(_Strict):
    id: str
    schemes: list[str]
    about: str
    sources: list[str]
    say: Text
    since: str
    state: str | None = None


class Fix(_Strict):
    fix: Text
    place: str
    sources: list[str]
    why: Text | None = None


class Cause(_Strict):
    meaning: str
    codes: list[str]
    why: Text
    fix: Text
    settle: str
    place: str
    take: list[str]
    sources: list[str]


class Then(_Strict):
    """An extra step that applies in one state only."""

    state: str
    causes: list[str]
    sources: list[str]
    say: Text


class LastSent(_Strict):
    month: str
    source: str


class Scheme(_Strict):
    phone: str
    phone_state: str | None = None  # Set when the number only works in one state.
    names: Text
    said: Text
    group: str
    number: Text
    needs_place: bool
    desk: str  # The one office that can open the record, for a caller who cannot open a page.
    checks: list[str]
    causes: list[str]
    page: str | None = None
    state: str | None = None
    last_sent: LastSent | None = None
    fix_for: dict[str, Fix] = {}
    then: Then | None = None


class NumberSplit(_Strict):
    above: int
    over: str
    within: str


class Option(_Strict):
    meaning: str
    shows: str | None = None
    clears: list[str] = []
    next: str | None = None
    also: Literal["do_scan"] | None = None
    said: Text | None = None


class Check(_Strict):
    ask: Text
    options: dict[str, Option]
    page: str | None = None
    number_split: NumberSplit | None = None


class PracticeRecord(_Strict):
    scheme: str
    last_paid: str
    shown: Text
    cause: str


class SupportGuide(_Strict):
    checked_on: str
    sources: dict[str, Source]
    pages: dict[str, Page]
    news: list[NewsItem]
    causes: dict[str, Cause]
    checks: dict[str, Check]
    schemes: dict[str, Scheme]
    practice: dict[str, PracticeRecord]

    @model_validator(mode="after")
    def _every_name_points_somewhere(self) -> "SupportGuide":
        """Fail at start-up rather than in the middle of a call."""
        sources, causes, checks = set(self.sources), set(self.causes), set(self.checks)
        for scheme_id, scheme in self.schemes.items():
            _known(f"{scheme_id} causes", scheme.causes, causes)
            _known(f"{scheme_id} checks", scheme.checks, checks)
            _known(f"{scheme_id} fixes", scheme.fix_for, set(scheme.causes))
            _known(f"{scheme_id} page", [scheme.page] if scheme.page else [], set(self.pages))
            for fix in scheme.fix_for.values():
                _known(f"{scheme_id} fix sources", fix.sources, sources)
            if scheme.then:
                _known(f"{scheme_id} next step", scheme.then.causes, set(scheme.causes))
                _known(f"{scheme_id} next step sources", scheme.then.sources, sources)
        for cause_id, cause in self.causes.items():
            _known(f"{cause_id} sources", cause.sources, sources)
        for item in self.news:
            _known(f"{item.id} sources", item.sources, sources)
            _known(f"{item.id} cause", [item.about], causes)
        for number, record in self.practice.items():
            _known(f"record {number}", [record.cause], set(self.schemes[record.scheme].causes))
        return self


def _known(where: str, names: object, allowed: set[str]) -> None:
    unknown = set(names) - allowed  # type: ignore[call-overload]
    if unknown:
        raise ValueError(f"{where}: unknown {sorted(unknown)}")


def load_guide(folder: Path) -> SupportGuide:
    def read(name: str) -> dict:
        return json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))

    return SupportGuide(
        **read("guide"),
        causes=read("causes"),
        checks=read("checks"),
        schemes=read("schemes"),
        practice=read("practice_records")["records"],
    )


@lru_cache(maxsize=1)
def get_guide() -> SupportGuide:
    return load_guide(get_settings().service_packs_dir / "support")
