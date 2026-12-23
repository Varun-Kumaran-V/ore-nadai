"""Gemini 3.5 Flash-Lite intent routing, structured JSON slot extraction, and verbalization."""

import asyncio
import re
import time
from dataclasses import dataclass
from typing import Any

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from app.config import get_settings
from app.core.fsm import ExtractedTurnData
from app.models.service_pack import ServicePack, SlotType


class _ExtractedSlotItem(BaseModel):
    """Typed extracted slot item compatible with Gemini response_schema."""

    name: str
    value_str: str | None = None
    value_num: float | None = None
    value_bool: bool | None = None
    unit: str | None = None
    unknown_by_user: bool = False


class _GeminiExtractionSchema(BaseModel):
    """Strict structured JSON schema returned by Gemini 3.5 Flash-Lite for Loop 1 NLU."""

    intent: str = "unknown"
    pack_id: str | None = None
    candidate_pack_ids: list[str] = Field(default_factory=list)
    confidence: float = 0.0
    caller_role: str = "applicant"
    proxy_mode: bool = False
    proxy_relationship: str | None = None
    is_correction: bool = False
    is_confirmation: bool = False
    is_denial: bool = False
    out_of_scope: bool = False
    out_of_scope_topic: str | None = None
    slots: list[_ExtractedSlotItem] = Field(default_factory=list)


@dataclass(slots=True)
class LLMCallMetadata:
    """Latency and token usage metadata from an LLM extraction or verbalization call."""

    llm_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    used_live_api: bool = False


class LLMRouter:
    """Decoupled NLU/NLG adapter (zero eligibility math, strictly JSON extraction + phrasing)."""

    MODEL_NAME = "gemini-3.5-flash-lite"

    def __init__(self, api_key: str | None = None) -> None:
        settings = get_settings()
        self.model_name = settings.gemini_loop1_model or self.MODEL_NAME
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
    def _heuristic_extract(
        utterance: str,
        *,
        active_pack_id: str | None = None,
        expected_slot: str | None = None,
        available_packs: dict[str, ServicePack] | None = None,
    ) -> ExtractedTurnData:
        """Deterministic multilingual keyword/pattern extractor for offline & test reliability."""
        text = utterance.strip()
        low = text.lower()
        data = ExtractedTurnData()

        # Trust / privacy / authority questions (S12)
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
            data.confidence = 0.92
            return data

        # Proxy caller cues (RQ-01 / S02)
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

        # Correction / confirmation / denial cues
        if any(kw in low for kw in ("actually", "correction", "sorry not", "change", "illai adhu", "nahi woh", "update")):
            data.is_correction = True
        if re.search(r"\b(yes|yeah|correct|confirm|aamam|sari|ok|okay|haan|ji|theek hai|proceed)\b", low) or any(
            tok in text for tok in ("ஆம்", "சரி", "हाँ", "ठीक है")
        ):
            data.is_confirmation = True
            data.intent = "confirm"
        elif re.search(r"\b(no|nahi|illai|nope|wrong|not correct)\b", low) or any(
            tok in text for tok in ("இல்லை", "नहीं")
        ):
            data.is_denial = True

        # Out-of-scope scheme detection (S18)
        out_of_scope_terms = (
            "pm awas",
            "housing scheme",
            "ration card new",
            "driving license",
            "passport",
            "mudra loan",
            "scholarship",
            "pm kisan",
            "old age pension",
            "kisan samman",
        )
        if active_pack_id is None and any(term in low for term in out_of_scope_terms):
            data.intent = "out_of_scope"
            data.out_of_scope = True
            data.out_of_scope_topic = text[:80]
            data.confidence = 0.90
            return data

        # Scheme routing against LIVE packs
        packs = available_packs or {}
        if active_pack_id is None:
            dwp_hits = any(
                kw in low
                for kw in (
                    "widow",
                    "vidhavai",
                    "vidhwa",
                    "husband passed",
                    "husband died",
                    "kanavar irandhu",
                    "pati guzar",
                    "oivoodhiyam",
                    "tn-dwp",
                )
            )
            inc_hits = any(
                kw in low
                for kw in (
                    "income certificate",
                    "varumanam sandrithazh",
                    "aay praman",
                    "rev-103",
                    "tn-inc",
                )
            )
            if dwp_hits and "TN-DWP" in packs:
                data.intent = "apply_scheme"
                data.pack_id = "TN-DWP"
                data.confidence = 0.90
            elif inc_hits and "TN-INC" in packs:
                data.intent = "apply_scheme"
                data.pack_id = "TN-INC"
                data.confidence = 0.90
            elif any(kw in low for kw in ("pension", "help", "scheme", "thittam", "yojana", "money")):
                data.intent = "vague_need"
                data.candidate_pack_ids = list(packs.keys())
                data.confidence = 0.50

        # Slot extraction
        slots: dict[str, Any] = {}
        unknown_markers = ("don't know", "dont know", "do not know", "theriyadhu", "theriyala", "pata nahi", "maloom nahi", "not sure")
        if expected_slot and any(m in low for m in unknown_markers):
            slots[expected_slot] = {"unknown_by_user": True}

        # Age extraction (supports "45 years" and "age 45" / "vayasu 45" / "வயது 50")
        age_match = re.search(
            r"(?:\b(?:age|aged|vayasu|umar)\s*(?:is|:)?\s*(\d{1,3})\b|\b(\d{1,3})\s*(?:years?\s*old|yrs?|vayasu|saal|age)\b)",
            low,
        ) or re.search(r"வயது\s*(\d{1,3})", text)
        if age_match:
            age_val = next((g for g in age_match.groups() if g), None)
            if age_val:
                slots["applicant_age"] = int(age_val)
        elif expected_slot == "applicant_age":
            bare_num = re.search(r"\b(\d{1,3})\b", low)
            if bare_num:
                slots["applicant_age"] = int(bare_num.group(1))

        # Income + unit extraction (anchored to income/currency/unit keywords so it never captures age)
        inc_match = re.search(
            r"(?:(?:annual|monthly|yearly|per\s*month|per\s*year|maasam|mahina|varusham|varumanam|income|kamai|salary|rs\.?|inr|₹)\s*(?:is|of|:)?\s*(?:rs\.?|inr|₹)?\s*(\d[\d,]*)\s*(?:(k|thousand)\b)?(?:\s*(per\s*month|monthly|maasam|mahina|per\s*year|annual|yearly|varusham|saal))?|"
            r"\b(\d[\d,]*)\s*(?:(k|thousand)\b)?\s*(per\s*month|monthly|maasam|mahina|per\s*year|annual|yearly|varusham|varumanam|income))",
            low,
        )
        if inc_match:
            num_str = inc_match.group(1) or inc_match.group(4) or ""
            k_suffix = inc_match.group(2) or inc_match.group(5)
            unit_raw = (inc_match.group(3) or inc_match.group(6) or "").strip()
            if num_str.replace(",", "").isdigit():
                raw_num = int(num_str.replace(",", ""))
                if k_suffix:
                    raw_num *= 1000
                context_window = low[max(0, inc_match.start() - 25) : min(len(low), inc_match.end() + 25)]
                if any(u in unit_raw for u in ("month", "maasam", "mahina")) or any(
                    u in context_window for u in ("monthly", "per month", "maasam", "mahina")
                ):
                    slots["annual_household_income"] = {"value": raw_num, "unit": "monthly"}
                elif (
                    any(u in unit_raw for u in ("year", "annual", "varusham", "saal"))
                    or any(
                        u in context_window for u in ("annual", "yearly", "per year", "varusham")
                    )
                    or raw_num >= 100
                ):
                    slots["annual_household_income"] = {"value": raw_num, "unit": "annual"}
        elif expected_slot == "annual_household_income":
            bare_inc = re.search(r"\b(\d[\d,]*)\b", low)
            if bare_inc:
                raw_num = int(bare_inc.group(1).replace(",", ""))
                unit_guess = "monthly" if any(u in low for u in ("month", "maasam", "mahina")) else "annual"
                slots["annual_household_income"] = {"value": raw_num, "unit": unit_guess}

        # Marital status
        if any(kw in low for kw in ("widow", "husband passed", "husband died", "vidhavai", "vidhwa")):
            slots["marital_status"] = "widow"
        elif "remarried" in low and ("yes" in low or "remarried" in low and "not" not in low and "no" not in low):
            slots["remarried"] = True

        # State & known TN districts
        if any(kw in low for kw in ("tamil nadu", "tamilnadu", "chennai", "madurai", "thanjavur", "coimbatore", "trichy", "salem", "tirunelveli")):
            slots["residency_state"] = "Tamil Nadu"
        for dist in ("chennai", "madurai", "thanjavur", "coimbatore", "trichy", "salem", "tirunelveli", "vellore", "erode"):
            if dist in low:
                slots["district"] = dist.title()
                break

        # Boolean expected slot answers
        bool_slots = {
            "receives_other_pension",
            "remarried",
            "has_valid_income_certificate",
            "has_ration_card_or_residence_proof",
            "has_husband_death_certificate",
            "aadhaar_bank_name_match",
            "npci_dbt_seeded",
        }
        if expected_slot in bool_slots and expected_slot not in slots:
            if data.is_denial or re.search(r"\b(don't have|dont have|nahi hai|illai|nahi|no)\b", low):
                slots[expected_slot] = False
            elif data.is_confirmation or re.search(r"\b(i have|irukku|hai|yes)\b", low):
                slots[expected_slot] = True

        if expected_slot in ("district", "taluk") and expected_slot not in slots and text and not unknown_markers_hit(low, unknown_markers):
            slots[expected_slot] = text.title()

        data.extracted_slots = slots
        return data

    async def extract_intent_and_slots(
        self,
        utterance: str,
        *,
        language: str = "tanglish",
        active_pack_id: str | None = None,
        expected_slot: str | None = None,
        available_packs: dict[str, ServicePack] | None = None,
    ) -> tuple[ExtractedTurnData, LLMCallMetadata]:
        """Extract scheme intent and candidate slots (never evaluates rules)."""
        t0 = time.perf_counter()
        if self._client is None:
            parsed = self._heuristic_extract(
                utterance,
                active_pack_id=active_pack_id,
                expected_slot=expected_slot,
                available_packs=available_packs,
            )
            return parsed, LLMCallMetadata(
                llm_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                used_live_api=False,
            )

        pack_list = ", ".join(
            f"{pid} ({p.name_en}; slots: {', '.join(s.name for s in p.slots)})"
            for pid, p in (available_packs or {}).items()
        )
        system_prompt = (
            "You are an NLU extractor for an Indian public-service voice assistant. "
            "Extract intent, matching LIVE pack_id (use exact pack_id like 'TN-DWP' or 'TN-INC'), "
            "proxy caller status (`caller` vs `applicant`), and typed slots in JSON using exact slot names "
            "from the pack (applicant_age, marital_status, residency_state, district, taluk, "
            "annual_household_income with unit='monthly' or 'annual', receives_other_pension, remarried, "
            "has_valid_income_certificate, has_ration_card_or_residence_proof). "
            "CRITICAL RULES: "
            "1) When user asks for widow pension ('widow'/'vidhavai'/'vidhwa'/'விதவை'/'विधवा'), "
            "set pack_id='TN-DWP' and include slot marital_status='widow' unless stated otherwise. "
            "2) Always normalize residency_state to canonical English ('Tamil Nadu' for 'தமிழ்நாடு'/'तमिलनाडु'/'TN'), "
            "and transliterate Tamil/Hindi district/taluk names cleanly to English when clear. "
            "3) If expected_slot is a boolean question and user replies yes/no ('ஆம்'/'இல்லை'/'haan'/'nahi'), "
            "emit a slot item with name=expected_slot and value_bool=true/false. "
            "4) NEVER compute eligibility or invent values. Set unknown_by_user=true if unknown. "
            f"Available LIVE packs: {pack_list}. Active pack: {active_pack_id}. Expected slot: {expected_slot}. "
            f"Language context: {language}."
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
            raw_json = (response.text if response is not None else None) or "{}"
            schema_obj = _GeminiExtractionSchema.model_validate_json(raw_json)
            usage = getattr(response, "usage_metadata", None)
            in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
            out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)

            slot_map: dict[str, Any] = {}
            alias_map = {
                "age": "applicant_age",
                "income": "annual_household_income",
                "monthly_income": "annual_household_income",
                "annual_income": "annual_household_income",
                "state": "residency_state",
                "income_certificate": "has_valid_income_certificate",
                "valid_income_certificate": "has_valid_income_certificate",
                "other_pension": "receives_other_pension",
                "receiving_other_pension": "receives_other_pension",
                "ration_card": "has_ration_card_or_residence_proof",
                "residence_proof": "has_ration_card_or_residence_proof",
                "death_certificate": "has_husband_death_certificate",
            }
            for item in schema_obj.slots:
                canonical_name = alias_map.get(item.name, item.name)
                if item.unknown_by_user:
                    slot_map[canonical_name] = {"unknown_by_user": True}
                    continue
                val: Any = (
                    item.value_bool
                    if item.value_bool is not None
                    else (item.value_num if item.value_num is not None else item.value_str)
                )
                if canonical_name == "applicant_age" and isinstance(val, float):
                    val = int(round(val))
                if canonical_name == "residency_state" and isinstance(val, str):
                    low_state = val.strip().lower()
                    if any(
                        tok in low_state
                        for tok in ("tamil nadu", "tamilnadu", "தமிழ்நாடு", "तमिलनाडु")
                    ) or low_state == "tn":
                        val = "Tamil Nadu"
                if canonical_name == "annual_household_income" and val is not None:
                    unit_val = item.unit or ("monthly" if "monthly" in item.name else "annual")
                    slot_map[canonical_name] = {"value": val, "unit": unit_val}
                elif val is not None:
                    slot_map[canonical_name] = val

            norm_pack_id = schema_obj.pack_id
            if norm_pack_id and available_packs and norm_pack_id not in available_packs:
                cand_id = norm_pack_id.strip().upper().replace("_", "-")
                if cand_id in available_packs:
                    norm_pack_id = cand_id
                elif "widow" in norm_pack_id.lower() and "TN-DWP" in available_packs:
                    norm_pack_id = "TN-DWP"
                elif "income" in norm_pack_id.lower() and "TN-INC" in available_packs:
                    norm_pack_id = "TN-INC"

            eff_pack_id = active_pack_id or norm_pack_id
            low_utt = utterance.lower()
            if (
                (eff_pack_id == "TN-DWP" or any(k in low_utt for k in ("widow", "vidhavai", "vidhwa", "விதவை", "विधवा")))
                and "marital_status" not in slot_map
                and active_pack_id is None
            ):
                slot_map["marital_status"] = "widow"

            if expected_slot and expected_slot not in slot_map and available_packs and eff_pack_id in available_packs:
                slot_def = available_packs[eff_pack_id].get_slot(expected_slot)
                if slot_def is not None and slot_def.type == SlotType.BOOL:
                    if schema_obj.is_denial:
                        slot_map[expected_slot] = False
                    elif schema_obj.is_confirmation:
                        slot_map[expected_slot] = True

            caller_role = "caller" if schema_obj.proxy_mode else schema_obj.caller_role
            if caller_role not in ("applicant", "caller"):
                caller_role = "caller" if "proxy" in caller_role else "applicant"

            result = ExtractedTurnData(
                intent=schema_obj.intent,
                pack_id=norm_pack_id,
                candidate_pack_ids=schema_obj.candidate_pack_ids,
                confidence=schema_obj.confidence,
                caller_role=caller_role,
                proxy_mode=schema_obj.proxy_mode or caller_role == "caller",
                proxy_relationship=schema_obj.proxy_relationship,
                extracted_slots=slot_map,
                is_correction=schema_obj.is_correction,
                is_confirmation=schema_obj.is_confirmation,
                is_denial=schema_obj.is_denial,
                out_of_scope=schema_obj.out_of_scope,
                out_of_scope_topic=schema_obj.out_of_scope_topic,
            )
            return result, LLMCallMetadata(
                llm_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                input_tokens=in_tok,
                output_tokens=out_tok,
                used_live_api=True,
            )
        except Exception:
            fallback = self._heuristic_extract(
                utterance,
                active_pack_id=active_pack_id,
                expected_slot=expected_slot,
                available_packs=available_packs,
            )
            return fallback, LLMCallMetadata(
                llm_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                used_live_api=False,
            )

    async def verbalize(
        self,
        prompt_spec: dict[str, Any],
        *,
        language: str = "tanglish",
        response_intent: str = "",
    ) -> tuple[str, LLMCallMetadata]:
        """Render a deterministic FSM prompt_spec into citizen-friendly speech text."""
        t0 = time.perf_counter()
        fallback_text = str(prompt_spec.get("fallback_text", ""))
        if self._client is None or not fallback_text:
            return fallback_text, LLMCallMetadata(
                llm_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                used_live_api=False,
            )

        script_guidance = (
            "Write Tamil words in native Tamil script (தமிழ்) and English terms in Latin script "
            "(never fully romanised Tamil). Example tanglish: "
            "'உங்கள் அம்மாவுக்கு Destitute Widow Pension eligibility உள்ளது. Documents check பண்ணலாமா?' "
            "Write Hindi words in Devanagari script (हिन्दी) and English terms in Latin script "
            "(never fully romanised Hindi). Example hinglish: "
            "'आपकी माताजी Destitute Widow Pension के लिए eligible हैं। क्या हम documents check करें?' "
            if language in ("tanglish", "hinglish")
            else ""
        )
        system_prompt = (
            "You are a warm, concise voice assistant for Indian citizens. "
            f"Rewrite the structured response strictly in {language} (natural spoken style, "
            f"max 2 short sentences, ask at most 1 question). {script_guidance}"
            "NEVER claim official government approval, guaranteed payouts, or live form submission. "
            "Preserve all helpline numbers, URLs, and numbers accurately."
        )
        try:
            response = None
            for attempt in range(2):
                try:
                    response = await self._client.aio.models.generate_content(
                        model=self.model_name,
                        contents=f"Intent: {response_intent}\nData: {prompt_spec}",
                        config=types.GenerateContentConfig(
                            system_instruction=system_prompt,
                            temperature=0.2,
                        ),
                    )
                    break
                except Exception:
                    if attempt == 0:
                        await asyncio.sleep(0.4)
                        continue
                    raise
            rendered = ((response.text if response is not None else None) or fallback_text).strip()
            usage = getattr(response, "usage_metadata", None)
            in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
            out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
            return rendered, LLMCallMetadata(
                llm_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                input_tokens=in_tok,
                output_tokens=out_tok,
                used_live_api=True,
            )
        except Exception:
            return fallback_text, LLMCallMetadata(
                llm_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                used_live_api=False,
            )


def unknown_markers_hit(low: str, markers: tuple[str, ...]) -> bool:
    """Return True if any unknown-fact marker appears in `low`."""
    return any(m in low for m in markers)
