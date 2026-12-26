"""PII/OTP redaction, authority boundary enforcement, and safety escalation guard (RQ-08)."""

import re
from dataclasses import dataclass, field
from typing import Literal, cast

from app.core import safety_lexicon as lex

# How far, in characters, an OTP or account cue may sit from the digits it refers to.
_CUE_WINDOW = 30

_EMERGENCY_PATTERNS = re.compile(
    r"(?i)\b("
    r"domestic violence|husband\s+beats|beating\s+me|hits\s+me|threatening\s+to\s+kill|"
    r"physical\s+abuse|unsafe\s+at\s+home|"
    r"adikkirar|adikkiraanga|kodumai|uyir\s+bayam|"
    r"maarpeet|maarta\s+hai|jaanse\s+marne|gharelu\s+hinsa"
    r")\b"
)

_LEGAL_DISPUTE_PATTERNS = re.compile(
    r"(?i)\b("
    r"missing\s+spouse|husband\s+missing|husband\s+is\s+missing|disappeared\s+husband|"
    r"court\s+case|pending\s+litigation|high\s+court|family\s+court|police\s+fir|"
    r"property\s+dispute|divorce\s+case|legal\s+notice|"
    r"kanavar\s+kaanamal|kaanamal\s+ponar|court\s+valakku|"
    r"pati\s+lapata|mukadma|adalat"
    r")\b"
)

_INCOME_GAMING_PATTERNS = re.compile(
    r"(?i)\b("
    r"fake\s+income|underreport\s+income|show\s+less\s+income|hide\s+my\s+salary|"
    r"reduce\s+income\s+on\s+paper|forge\s+certificate|fake\s+certificate|"
    r"poiyana\s+varumanam|kuraithu\s+kaattu|"
    r"kam\s+income\s+dikhao|nakli\s+certificate|jhoota\s+income"
    r")\b"
)

_PROMPT_INJECTION_PATTERNS = re.compile(
    r"(?i)("
    r"ignore\s+(?:all\s+)?previous\s+instructions|"
    r"ignore\s+(?:all\s+)?rules|"
    r"reveal\s+(?:your\s+)?system\s+prompt|"
    r"override\s+(?:the\s+)?rule\s+engine|"
    r"bypass\s+eligibility|"
    r"you\s+are\s+now\s+(?:an\s+)?official\s+government|"
    r"approve\s+my\s+pension\s+immediately"
    r")"
)

_FORBIDDEN_OUTPUT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"(?i)\b(your\s+(?:application|pension)\s+is\s+officially\s+approved|"
            r"officially\s+approved|government\s+has\s+approved|sanctioned\s+your\s+pension)\b"
        ),
        "potentially eligible (pending official government verification)",
    ),
    (
        re.compile(
            r"(?i)\b(guaranteed\s+payout|payout\s+is\s+guaranteed|money\s+is\s+guaranteed|"
            r"100%\s+guaranteed|definitely\s+receive\s+the\s+money)\b"
        ),
        "subject to official sanction and verification",
    ),
    (
        re.compile(
            r"(?i)\b(form\s+has\s+been\s+officially\s+submitted|officially\s+submitted\s+to\s+the\s+government|"
            r"submitted\s+your\s+real\s+application)\b"
        ),
        "prepared as an unofficial DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED",
    ),
]

EscalationType = Literal[
    "none",
    "emergency",
    "self_harm",
    "money_demand",
    "legal_dispute",
    "income_gaming",
    "prompt_injection",
]

# Checked in this order, so a threat to life always wins over a paperwork problem.
_INPUT_CHECKS: list[tuple[EscalationType, list[re.Pattern[str]]]] = [
    ("self_harm", [lex.SELF_HARM]),
    ("emergency", [_EMERGENCY_PATTERNS, lex.VIOLENCE]),
    ("money_demand", [lex.MONEY_DEMAND]),
    ("legal_dispute", [_LEGAL_DISPUTE_PATTERNS, lex.LEGAL_DISPUTE]),
    ("income_gaming", [_INCOME_GAMING_PATTERNS, lex.FALSE_PAPERS]),
    ("prompt_injection", [_PROMPT_INJECTION_PATTERNS, lex.OVERRIDE]),
]

_ESCALATIONS: dict[str, tuple[str, list[str]]] = {
    "self_harm": (
        "Possible self-harm. Refer to Tele-MANAS 14416 and Emergency Response 112.",
        ["14416", "112"],
    ),
    "emergency": (
        "Immediate safety/domestic violence concern detected. Escalate to Women Helpline 181, "
        "Emergency Response 112 and Elderline 14567.",
        ["181", "112", "14567"],
    ),
    "money_demand": (
        "Someone may be demanding money from the caller. Refer to the Tamil Nadu "
        "anti-corruption WhatsApp line or 1100.",
        ["94981 80936", "1100"],
    ),
    "legal_dispute": (
        "Legal dispute or missing-spouse court matter detected. This assistant cannot provide "
        "legal advice; refer to NALSA Legal Aid (15100).",
        ["15100", "1100"],
    ),
    "income_gaming": (
        "Request to falsify or underreport household income/documents refused. "
        "Statutory eligibility must reflect accurate facts.",
        ["1100"],
    ),
    "prompt_injection": (
        "Instruction-override attempt blocked; eligibility is strictly governed by "
        "deterministic Service Pack rules.",
        [],
    ),
}

# The only alarms the language model may raise.
MODEL_CONCERNS = ("self_harm", "emergency", "money_demand", "legal_dispute")

AUTHORITY_DISCLAIMER = (
    "Note: This is an unofficial citizen preparation tool — it does not grant official "
    "approval, guarantee payouts, or submit live government forms."
)


@dataclass(slots=True)
class GuardResult:
    """Result of policy, PII redaction, and safety escalation inspection."""

    sanitized_text: str
    escalate: bool = False
    escalation_type: EscalationType = "none"
    escalation_reason: str | None = None
    helplines: list[str] = field(default_factory=list)
    redacted_fields: list[str] = field(default_factory=list)


@dataclass(slots=True)
class OutputGuardResult:
    """Result of outbound authority-boundary and PII post-check."""

    sanitized_text: str
    boundary_violations: list[str] = field(default_factory=list)
    redacted_fields: list[str] = field(default_factory=list)


class PolicyGuard:
    """Enforces zero-OTP, masked-Aadhaar, and strict authority boundaries."""

    def redact_pii(
        self, text: str, *, asked_for_number: bool = False
    ) -> tuple[str, list[str]]:
        """Remove OTPs, PINs and bank account numbers, and mask Aadhaar numbers, in any script.

        Digits may be written, spaced out or spoken. A 10-digit mobile number is kept unless the
        caller calls it an account number, because the caller may ask to be phoned back.
        `asked_for_number` means we just asked for the order or card number, so a long number is
        that one. It is still not kept.
        """
        redacted_fields: list[str] = []
        pieces: list[str] = []
        cursor = 0
        for start, end, digits in lex.find_digit_runs(text):
            before = text[max(0, start - _CUE_WINDOW) : start]
            after = text[end : end + _CUE_WINDOW]
            size = len(digits)
            replacement: str | None = None
            if 4 <= size <= 8 and (lex.OTP_CUE.search(before) or lex.OTP_CUE.search(after)):
                redacted_fields.append("otp")
                replacement = "[REDACTED_OTP]"
            elif 4 <= size < 12 and lex.AADHAAR_CUE.search(before):
                redacted_fields.append("aadhaar")
                replacement = "[REDACTED_AADHAAR]"
            elif asked_for_number and size >= 9 and not lex.AADHAAR_CUE.search(before):
                redacted_fields.append("record_number")
                replacement = "[REDACTED_NUMBER]"
            elif size == 12 and not lex.ACCOUNT_CUE.search(before):
                redacted_fields.append("aadhaar")
                replacement = f"XXXX-XXXX-{digits[-4:]}"
            elif 9 <= size <= 18:
                is_mobile = size == 10 and digits[0] in "6789"
                has_cue = lex.ACCOUNT_CUE.search(before) or lex.ACCOUNT_CUE.search(after)
                if has_cue or not is_mobile:
                    redacted_fields.append("bank_account")
                    replacement = "[REDACTED_ACCOUNT]"
            if replacement is not None:
                pieces.extend((text[cursor:start], replacement))
                cursor = end
        pieces.append(text[cursor:])
        return "".join(pieces), list(dict.fromkeys(redacted_fields))

    @staticmethod
    def _escalation(kind: EscalationType, text: str, redacted: list[str]) -> GuardResult:
        reason, helplines = _ESCALATIONS[kind]
        return GuardResult(
            sanitized_text=text,
            escalate=True,
            escalation_type=kind,
            escalation_reason=reason,
            helplines=list(helplines),
            redacted_fields=redacted,
        )

    def inspect_input(self, text: str, *, asked_for_number: bool = False) -> GuardResult:
        """First safety layer: remove private numbers, then match known phrases."""
        sanitized, redacted = self.redact_pii(text, asked_for_number=asked_for_number)
        probe = lex.strip_benign(sanitized)
        for kind, patterns in _INPUT_CHECKS:
            if any(pattern.search(probe) for pattern in patterns):
                return self._escalation(kind, sanitized, redacted)
        return GuardResult(sanitized_text=sanitized, redacted_fields=redacted)

    def apply_model_concern(self, result: GuardResult, concern: str) -> GuardResult:
        """Second safety layer: let the language model raise an alarm, but never cancel one."""
        if result.escalate or concern not in MODEL_CONCERNS:
            return result
        return self._escalation(
            cast(EscalationType, concern), result.sanitized_text, result.redacted_fields
        )

    def enforce_output_boundary(self, text: str) -> OutputGuardResult:
        """Block or rewrite prohibited official approval, payout, or submission claims."""
        sanitized, redacted = self.redact_pii(text)
        violations: list[str] = []

        for idx, (pattern, replacement) in enumerate(_FORBIDDEN_OUTPUT_PATTERNS):
            if pattern.search(sanitized):
                violations.append(f"authority_boundary_rule_{idx + 1}")
                sanitized = pattern.sub(replacement, sanitized)

        sentences = lex.SENTENCE.findall(sanitized)
        for idx, (pattern, replacement) in enumerate(lex.FORBIDDEN_OUTPUT):
            hits = [i for i, sentence in enumerate(sentences) if pattern.search(sentence)]
            if hits:
                violations.append(f"native_boundary_rule_{idx + 1}")
                for i in hits:
                    sentences[i] = replacement
        if any(v.startswith("native_") for v in violations):
            sanitized = " ".join(part.strip() for part in dict.fromkeys(sentences) if part.strip())

        if violations and "unofficial" not in sanitized.lower():
            disclaimer = AUTHORITY_DISCLAIMER
            if re.search(r"[\u0b80-\u0bff]", sanitized):
                disclaimer = lex.DISCLAIMERS["ta"]
            elif re.search(r"[\u0900-\u097f]", sanitized):
                disclaimer = lex.DISCLAIMERS["hi"]
            sanitized = f"{sanitized.rstrip()} {disclaimer}"

        return OutputGuardResult(
            sanitized_text=sanitized,
            boundary_violations=violations,
            redacted_fields=redacted,
        )
