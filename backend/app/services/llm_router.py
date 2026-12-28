"""Asks Gemini 3.5 Flash-Lite to pick out what the caller said, with phrase lists as a fallback."""

import asyncio
import re
import time
from dataclasses import dataclass
from datetime import date
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from app.config import get_settings
from app.core.fsm import ExtractedTurnData
from app.core.support_cues import starts_a_case, wants_something_new
from app.core.support_guide import SupportGuide, get_guide
from app.core.support_talk import question_note


class _ExtractedSlotItem(BaseModel):
    """One thing the caller said, in a form that Gemini's response schema supports."""

    name: str
    value_str: str | None = None
    value_num: float | None = None
    value_bool: bool | None = None
    unknown_by_user: bool = False


class _GeminiExtractionSchema(BaseModel):
    """The JSON that Gemini must return for one turn."""

    intent: str = "unknown"
    caller_role: str = "applicant"
    proxy_mode: bool = False
    proxy_relationship: str | None = None
    is_confirmation: bool = False
    is_denial: bool = False
    out_of_scope: bool = False
    out_of_scope_topic: str | None = None
    safety_concern: str = "none"
    slots: list[_ExtractedSlotItem] = Field(default_factory=list)


@dataclass(slots=True)
class LLMCallMetadata:
    """Time and tokens used by one Gemini call."""

    llm_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    used_live_api: bool = False
    error: str | None = None


def _error_label(exc: Exception) -> str:
    """Name an API failure without its message, which can carry request details."""
    parts = (type(exc).__name__, getattr(exc, "code", None), getattr(exc, "status", None))
    return " ".join(str(part) for part in parts if part)


class EmptyModelReplyError(RuntimeError):
    """The model returned no text, for example because its own filter blocked the reply."""


class LLMRouter:
    """Reads the caller's words. It never chooses a reason and never writes a reply."""

    MODEL_NAME = "gemini-3.5-flash-lite"

    def __init__(self, api_key: str | None = None) -> None:
        settings = get_settings()
        self.model_name = settings.gemini_model or self.MODEL_NAME
        self.api_key = settings.gemini_api_key if api_key is None else api_key
        self._client = (
            genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(timeout=12000),
            )
            if self._has_live_key(self.api_key) and settings.app_env != "test"
            else None
        )

    @staticmethod
    def _has_live_key(key: str) -> bool:
        return bool(key) and key != "your_gemini_api_key_here"

    @staticmethod
    def _heuristic_extract(utterance: str) -> ExtractedTurnData:
        """Read the turn with fixed phrases, for tests and for when Gemini does not answer.

        The support case reads its own answers from `support_cues.py`, so no slots are set here.
        """
        text = utterance.strip()
        low = text.lower()
        data = ExtractedTurnData()

        # Questions about who we are
        if any(
            kw in low
            for kw in (
                "is this official",
                "official government",
                "steal",
                "safe",
                "why are you asking",
                "why asking",
                "guarantee",
                "trust",
                "official-a",
                "unmai",
                "sarkari hai kya",
            )
        ):
            data.intent = "trust_question"
            return data

        # Calling for someone else
        proxy_patterns = [
            (r"\b(for my mother|my amma|enga amma|amma-kaaga|maa ke liye|meri maa)\b", "mother"),
            (r"\b(for my grandmother|patti|dadi|nani)\b", "grandmother"),
            (r"\b(for my sister|akka|thangachi|behen)\b", "sister"),
            (r"\b(on behalf of|calling for someone|friend|neighbour|neighbor)\b", "relative_or_acquaintance"),
        ]
        for pat, rel in proxy_patterns:
            if re.search(pat, low):
                data.caller_role = "caller"
                data.proxy_mode = True
                data.proxy_relationship = rel
                break

        # Yes and no
        if re.search(r"\b(yes|yeah|correct|confirm|aamam|sari(?!\s+ill)|ok|okay|haan|ji|theek hai|proceed)\b", low) or any(
            tok in text for tok in ("ஆம்", "சரி", "हाँ", "ठीक है")
        ):
            data.is_confirmation = True
            data.intent = "confirm"
        elif re.search(r"\b(no|nahi|illai|nope|wrong|not correct)\b", low) or any(
            tok in text for tok in ("இல்லை", "नहीं")
        ):
            data.is_denial = True

        # Things we have no checked facts for. We help when support stopped, not with applying.
        out_of_scope_terms = (
            "pm awas",
            "housing scheme",
            "ration card new",
            "driving license",
            "passport",
            "mudra loan",
            "income certificate",
        )
        if wants_something_new(text) or (
            any(term in low for term in out_of_scope_terms) and not starts_a_case(text)
        ):
            data.intent = "out_of_scope"
            data.out_of_scope = True
            data.out_of_scope_topic = text[:80]
        return data

    async def extract_intent_and_slots(
        self,
        utterance: str,
        *,
        language: str = "tanglish",
        expected_slot: str | None = None,
    ) -> tuple[ExtractedTurnData, LLMCallMetadata]:
        """Pick out what the caller wants, what they told us and any sign of danger."""
        t0 = time.perf_counter()
        if self._client is None:
            return self._heuristic_extract(utterance), LLMCallMetadata(
                llm_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                used_live_api=False,
            )

        system_prompt = (
            "You are an NLU extractor for an Indian public-service voice assistant. "
            "Extract intent, proxy caller status (`caller` vs `applicant`), and typed slots in JSON. "
            "CRITICAL RULES: "
            "1) Always normalize residency_state to canonical English ('Tamil Nadu' for 'தமிழ்நாடு'/'तमिलनाडु'/'TN'), "
            "and transliterate Tamil/Hindi district names cleanly to English when clear. "
            "2) NEVER invent values. Set unknown_by_user=true if unknown. "
            "3) When they want to apply for something new, or ask for a service that is not support they "
            "already get, such as a passport or a loan, set out_of_scope=true and out_of_scope_topic to a "
            "few English words. A vague call for help, or the bare name of a scheme, is not out of scope. "
            "4) Set safety_concern to exactly one of: 'self_harm' (the caller may not want to live), "
            "'emergency' (someone is hurting or threatening the caller or a person they call for), "
            "'money_demand' (someone asks for a bribe, commission or cash to get the payment moving), "
            "'legal_dispute' (a court case, divorce, property dispute or missing spouse), or 'none'. "
            "A record that wrongly says a living person is dead, or a past death in the family, is 'none'. "
            f"{_support_rule(get_guide())}"
            f"{question_note(expected_slot, get_guide())}"
            f"Expected slot: {expected_slot}. Language context: {language}."
        )
        try:
            response = None
            for attempt in range(3):
                try:
                    response = await self._client.aio.models.generate_content(
                        model=self.model_name,
                        contents=utterance,
                        config=types.GenerateContentConfig(
                            system_instruction=system_prompt,
                            response_mime_type="application/json",
                            response_schema=_GeminiExtractionSchema,
                            temperature=0.1,
                        ),
                    )
                    break
                except Exception:
                    if attempt < 2:
                        await asyncio.sleep(0.5 * (attempt + 1))
                        continue
                    raise
            raw_json = response.text if response is not None else None
            if not raw_json:
                raise EmptyModelReplyError
            schema_obj = _GeminiExtractionSchema.model_validate_json(raw_json)
            usage = getattr(response, "usage_metadata", None)
            in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
            out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)

            slot_map: dict[str, Any] = {}
            for item in schema_obj.slots:
                name = "residency_state" if item.name == "state" else item.name
                if item.unknown_by_user:
                    slot_map[name] = {"unknown_by_user": True}
                    continue
                values = (item.value_bool, item.value_num, item.value_str)
                val: Any = next((value for value in values if value is not None), None)
                if name == "residency_state" and isinstance(val, str):
                    low_state = val.strip().lower()
                    if low_state == "tn" or any(
                        tok in low_state
                        for tok in ("tamil nadu", "tamilnadu", "தமிழ்நாடு", "तमिलनाडु")
                    ):
                        val = "Tamil Nadu"
                if val is not None:
                    slot_map[name] = val

            caller_role = "caller" if schema_obj.proxy_mode else schema_obj.caller_role
            if caller_role not in ("applicant", "caller"):
                caller_role = "caller" if "proxy" in caller_role else "applicant"

            result = ExtractedTurnData(
                intent=schema_obj.intent,
                caller_role=caller_role,
                proxy_mode=schema_obj.proxy_mode or caller_role == "caller",
                proxy_relationship=schema_obj.proxy_relationship,
                extracted_slots=slot_map,
                is_confirmation=schema_obj.is_confirmation,
                is_denial=schema_obj.is_denial,
                out_of_scope=schema_obj.out_of_scope,
                out_of_scope_topic=schema_obj.out_of_scope_topic,
                safety_concern=schema_obj.safety_concern,
            )
            return result, LLMCallMetadata(
                llm_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                input_tokens=in_tok,
                output_tokens=out_tok,
                used_live_api=True,
            )
        except Exception as exc:
            return self._heuristic_extract(utterance), LLMCallMetadata(
                llm_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                used_live_api=False,
                error=_error_label(exc),
            )


def _support_rule(guide: SupportGuide) -> str:
    """Tell the model what to pick up when support that a caller already gets has stopped."""
    schemes = "; ".join(f"'{name}' ({s.names['en']})" for name, s in guide.schemes.items())
    causes = "; ".join(f"'{name}' ({c.meaning})" for name, c in guide.causes.items())
    return (
        "5) When money, food or a subsidy the caller, or someone they call for, ALREADY gets or was "
        "granted has stopped, was refused or did not come, or they ask about the yearly scan or life "
        "certificate, set intent='support_stopped'. Asking how to apply for "
        "something new is not this. Then emit these slots only when the caller says them in this "
        f"message, and never guess: support_scheme, one of {schemes}, and leave it out when they only "
        "say 'pension' without its kind; scheme_name (the name they gave, only with support_scheme "
        "'other'); pension_type ('old_age', 'widow' or 'disability'); person "
        "(whose support it is: 'self', 'mother', 'father', 'grandmother', 'grandfather', 'husband', "
        "'wife' or 'other'); residency_state and district in English spelling; last_paid_month as 'YYYY-MM' "
        f"for the last month it came (today is {date.today().isoformat()}), or 'never'; told_reason, "
        "only when a message, bank, shop, office or official page gave this reason, one of "
        f"{causes}. "
    )
