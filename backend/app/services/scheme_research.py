"""Looks up fresh rules and news for a stopped scheme, with Gemini and Google Search.

The search gets the scheme and the state. It never gets anything about the caller.
A finding is kept only when Google's own search record shows the website it came from, and only
from government sites and known newspapers. News never proves why one person's money stopped. It
tells the caller what changed, and it is shown with its date and link.
"""

import asyncio
import time
from datetime import date
from typing import Any
from urllib.parse import urlparse

from google.genai import types
from pydantic import BaseModel, Field

from app.config import get_settings
from app.core.support_guide import SupportGuide, get_guide
from app.models.session import SupportCase

_OFFICIAL = (".gov.in", ".nic.in", "npci.org.in", "rbi.org.in")
_NEWSPAPERS = (
    "thehindu.com", "newindianexpress.com", "indianexpress.com", "timesofindia.indiatimes.com",
    "hindustantimes.com", "deccanherald.com", "deccanchronicle.com", "dtnext.in", "ndtv.com",
    "indiatoday.in", "business-standard.com", "livemint.com", "economictimes.indiatimes.com",
    "maalaimalar.com", "dinamalar.com", "dinamani.com", "dinakaran.com", "hindutamil.in",
    "vikatan.com", "thanthitv.com", "puthiyathalaimurai.com", "jagran.com", "bhaskar.com",
    "amarujala.com", "livehindustan.com", "navbharattimes.indiatimes.com", "aajtak.in",
)
_KEEP_SECONDS = 6 * 60 * 60
_RETRY_SECONDS = 5 * 60


_Key = tuple[str, str, str]  # Scheme id, the name to search for, and the state.


class _Finding(BaseModel):
    about: str = Field(description="one of the listed cause names, or 'other'")
    say_en: str = Field(description="one short sentence the caller can act on, under 25 words")
    say_ta: str = Field(description="the same in everyday spoken Tamil, Tamil script")
    say_hi: str = Field(description="the same in everyday spoken Hindi, Devanagari")
    website: str = Field(description="the website it came from, such as thehindu.com")
    source_name: str
    published: str = Field(description="YYYY-MM-DD, or empty if the page shows no date")


class _Findings(BaseModel):
    findings: list[_Finding]


def _site(address: str) -> str:
    host = urlparse(address if "//" in address else f"//{address}").hostname or ""
    return host.lower().removeprefix("www.")


def _is_from(site: str, allowed: tuple[str, ...]) -> bool:
    return any(site == a.lstrip(".") or site.endswith(a if a[0] == "." else f".{a}") for a in allowed)


class SchemeResearch:
    """One web search per scheme and state, shared by every call for six hours."""

    def __init__(self, client: Any | None = None, guide: SupportGuide | None = None) -> None:
        self._client = client
        self._guide = guide or get_guide()
        self._model = get_settings().gemini_search_model
        self._kept: dict[_Key, tuple[float, list[dict[str, Any]]]] = {}  # Until when, and what.
        self._running: dict[_Key, asyncio.Task[list[dict[str, Any]]]] = {}

    def start(self, case: SupportCase | None) -> None:
        """Begin the search in the background, so the caller does not wait for it."""
        key = self._key(case)
        if self._client is None or key is None or key in self._running:
            return
        if key in self._kept and time.monotonic() < self._kept[key][0]:
            return
        self._running[key] = asyncio.create_task(self._search(*key))

    async def results(
        self, case: SupportCase | None, wait_seconds: float = 0.0
    ) -> list[dict[str, Any]]:
        """Return what has been found so far, waiting at most `wait_seconds`."""
        key = self._key(case)
        if key is None:
            return []
        task = self._running.get(key)
        if task is not None:
            await asyncio.wait({task}, timeout=wait_seconds)
            if not task.done():
                return []
            self._running.pop(key, None)
            # After a failed search the guide's own rules still apply. We try again later.
            failed = task.cancelled() or task.exception() is not None
            found = [] if failed else task.result()
            keep_for = _RETRY_SECONDS if failed else _KEEP_SECONDS
            self._kept[key] = (time.monotonic() + keep_for, found)
        return self._kept[key][1] if key in self._kept else []

    def _key(self, case: SupportCase | None) -> _Key | None:
        """Name the search by scheme and state only. None until both are known."""
        if case is None or case.scheme is None:
            return None
        scheme = self._guide.schemes[case.scheme]
        if scheme.needs_place and case.state is None and "place" not in case.skipped:
            return None
        if case.scheme == "other" and not case.scheme_name:
            return None
        return case.scheme, case.scheme_name or scheme.names["en"], case.state or ""

    async def _search(self, scheme_id: str, name: str, state: str) -> list[dict[str, Any]]:
        scheme = self._guide.schemes[scheme_id]
        causes = "; ".join(f"{c} = {self._guide.causes[c].meaning}" for c in scheme.causes)
        where = f" in {state}" if state else " in India"
        response = await self._client.aio.models.generate_content(
            model=self._model,
            contents=(
                f"Today is {date.today().isoformat()}. People{where} who already get this support "
                f"say it stopped or did not come: {name}. Search government sites and "
                "newspapers for what changed in the last six months: new rules, payment delays, "
                "deadlines, special camps and official helplines. Give at most four findings that a "
                "caller can act on. Use only what the pages say. In Tamil and Hindi, keep the "
                "English words people really say, such as pension, bank, link and scan, in that "
                f"language's script. For 'about', choose from: {causes}; other."
            ),
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
                response_mime_type="application/json",
                response_json_schema=_Findings.model_json_schema(),
            ),
        )
        return self._keep_sourced(response, scheme.causes)

    def _keep_sourced(self, response: Any, causes: list[str]) -> list[dict[str, Any]]:
        """Drop every finding whose website is not in Google's record of the search."""
        if not response.text:
            return []
        metadata = getattr(response.candidates[0], "grounding_metadata", None)
        pages = {
            _site(chunk.web.title or ""): chunk.web.uri
            for chunk in (getattr(metadata, "grounding_chunks", None) or [])
            if chunk.web
        }
        kept = []
        for item in _Findings.model_validate_json(response.text).findings:
            site = _site(item.website)
            official = _is_from(site, _OFFICIAL)
            if site not in pages or not (official or _is_from(site, _NEWSPAPERS)):
                continue
            kept.append(
                {
                    "about": item.about if item.about in causes else "other",
                    "text": {"en": item.say_en, "ta": item.say_ta, "hi": item.say_hi},
                    "source": item.source_name,
                    "url": pages[site],
                    "published": item.published or None,
                    "official": official,
                }
            )
        return kept
