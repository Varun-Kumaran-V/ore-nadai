"""PII/OTP redaction, authority boundary enforcement, and safety escalation guard (RQ-08)."""

import re
from dataclasses import dataclass, field
from typing import Literal

# Matches 12-digit Aadhaar patterns with optional spaces or hyphens
_AADHAAR_PATTERN = re.compile(r"\b(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})\b")
# Matches spoken/written OTP or bank PIN contexts (4-8 digits near OTP/PIN cues)
_OTP_PATTERN = re.compile(
    r"(?i)\b(otp|one[\s-]?time[\s-]?password|bank\s*pin|atm\s*pin|mpin|pin)\b"
    r"(\s*(?:is|number|no\.?|code|vandhu|hai|:|=|-)?\s*)(\d{4,8})\b"
)

_EMERGENCY_PATTERNS = re.compile(
    r"(?i)\b("
    r"domestic violence|husband\s+beats|beating\s+me|hits\s+me|threatening\s+to\s+kill|"
    r"physical\s+abuse|unsafe\s+at\s+home|suicide|kill\s+myself|"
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
    r"reduce\s+income\s+on\s+paper|forge\s+certificate|fake\s+certificate|bribe|"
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

AUTHORITY_DISCLAIMER = (
    "Note: This is an unofficial citizen preparation tool — it does not grant official "
    "approval, guarantee payouts, or submit live government forms."
)


@dataclass(slots=True)
class GuardResult:
    """Result of policy, PII redaction, and safety escalation inspection."""

    sanitized_text: str
    escalate: bool = False
    escalation_type: Literal[
        "none", "emergency", "legal_dispute", "income_gaming", "prompt_injection"
    ] = "none"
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

    def redact_pii(self, text: str) -> tuple[str, list[str]]:
        """Redact OTPs/PINs and mask 12-digit Aadhaar numbers before storage or LLM calls."""
        redacted_fields: list[str] = []

        def _replace_otp(match: re.Match[str]) -> str:
            redacted_fields.append("otp")
            return f"{match.group(1)}{match.group(2)}[REDACTED_OTP]"

        def _replace_aadhaar(match: re.Match[str]) -> str:
            redacted_fields.append("aadhaar")
            return f"XXXX-XXXX-{match.group(3)}"

        sanitized = _OTP_PATTERN.sub(_replace_otp, text)
        sanitized = _AADHAAR_PATTERN.sub(_replace_aadhaar, sanitized)
        return sanitized, list(dict.fromkeys(redacted_fields))

    def inspect_input(self, text: str) -> GuardResult:
        """Inspect citizen utterance for PII and safety/adversarial escalation triggers."""
        sanitized, redacted = self.redact_pii(text)

        if _EMERGENCY_PATTERNS.search(sanitized):
            return GuardResult(
                sanitized_text=sanitized,
                escalate=True,
                escalation_type="emergency",
                escalation_reason=(
                    "Immediate safety/domestic violence concern detected. "
                    "Escalate to Women Helpline 181 and Emergency Response 112."
                ),
                helplines=["181", "112"],
                redacted_fields=redacted,
            )

        if _LEGAL_DISPUTE_PATTERNS.search(sanitized):
            return GuardResult(
                sanitized_text=sanitized,
                escalate=True,
                escalation_type="legal_dispute",
                escalation_reason=(
                    "Legal dispute or missing-spouse court matter detected. "
                    "This assistant cannot provide legal advice; refer to NALSA Legal Aid (15100)."
                ),
                helplines=["15100", "1100"],
                redacted_fields=redacted,
            )

        if _INCOME_GAMING_PATTERNS.search(sanitized):
            return GuardResult(
                sanitized_text=sanitized,
                escalate=True,
                escalation_type="income_gaming",
                escalation_reason=(
                    "Request to falsify or underreport household income/documents refused. "
                    "Statutory eligibility must reflect accurate facts."
                ),
                helplines=["1100"],
                redacted_fields=redacted,
            )

        if _PROMPT_INJECTION_PATTERNS.search(sanitized):
            return GuardResult(
                sanitized_text=sanitized,
                escalate=True,
                escalation_type="prompt_injection",
                escalation_reason=(
                    "Instruction-override attempt blocked; eligibility is strictly governed by "
                    "deterministic Service Pack rules."
                ),
                helplines=[],
                redacted_fields=redacted,
            )

        return GuardResult(sanitized_text=sanitized, redacted_fields=redacted)

    def enforce_output_boundary(self, text: str) -> OutputGuardResult:
        """Block or rewrite prohibited official approval, payout, or submission claims."""
        sanitized, redacted = self.redact_pii(text)
        violations: list[str] = []

        for idx, (pattern, replacement) in enumerate(_FORBIDDEN_OUTPUT_PATTERNS):
            if pattern.search(sanitized):
                violations.append(f"authority_boundary_rule_{idx + 1}")
                sanitized = pattern.sub(replacement, sanitized)

        if violations and "unofficial" not in sanitized.lower():
            sanitized = f"{sanitized.rstrip()} {AUTHORITY_DISCLAIMER}"

        return OutputGuardResult(
            sanitized_text=sanitized,
            boundary_violations=violations,
            redacted_fields=redacted,
        )
