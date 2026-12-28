# Security & Citizen Safety Policy

## 1. Non-Negotiable Citizen Data & Authority Rules

Ore Nadai is an **unofficial citizen preparation tool**. Because it handles vulnerable citizens' life circumstances and government scheme inquiries, all contributors and deployments MUST enforce the following safeguards in `backend/app/core/policy_guard.py` and across the stack:

### Zero-OTP & Zero-Full-Aadhaar Rule
- **Never store, log, or echo One-Time Passwords (OTPs) or bank PINs.** Any spoken or typed 4–8 digit OTP/PIN detected by `policy_guard.py` must be immediately redacted to `[REDACTED_OTP]` before persistence, telemetry logging, or LLM context forwarding.
- **Never store or log full 12-digit Aadhaar numbers.** Any 12-digit Aadhaar sequence (with or without spaces/hyphens) must be masked immediately to `XXXX-XXXX-1234` (retaining at most the last 4 digits if needed for session continuity, or redacted entirely in audit logs).
- **Audio & Transcript Retention:** Raw citizen audio buffers are processed transiently in memory; the saved record holds the facts of the case without private numbers, the state changes, and the time and cost of each turn.

### Strict Authority Boundaries
- The assistant must **never** claim official government approval, guarantee benefit payouts, or impersonate a government official or portal.
- The assistant must **never** log in to a government site, submit a form or change a record. The family opens the official page and hands over the letter themselves.
- The assistant must **never** decide who should get a scheme. The office makes the final decision.
- The assistant must **never** provide legal advice or coach citizens to falsify income, marital status, or landholding details.
- **High-Risk Escalations:** Legal disputes (e.g., missing spouse cases, active court proceedings) and domestic violence or safety emergencies must trigger an immediate transition to `ESCALATE` with verified national helpline numbers (`181` Women Helpline, `112` Emergency Response).

### Facts Need a Source
- Reasons, fixes, offices and papers come only from `backend/service_packs/support/`, where each one names its source.
- Gemini and news never choose the reason. A reason counts only when a record, a photo, an official message or a direct answer shows it.

---

## 2. Reporting a Vulnerability

If you discover a security issue, PII leakage vector, prompt injection bypass, or a way to get a reason without proof:

1. **Do NOT open a public GitHub issue** with exploit payloads or unredacted citizen data.
2. Report privately via GitHub Security Advisories (**Security -> Advisories -> Report a vulnerability**) or email the maintainers directly with:
   - Affected component (e.g., `policy_guard.py`, `ws_citizen.py`, `support_case.py`)
   - Steps to reproduce or test case ID
   - Impact assessment (PII exposure, authority boundary violation, or RCE/injection)
3. We aim to acknowledge reports within **48 hours** and provide a remediation plan within **7 days**.

## 3. Supported Versions

| Version | Supported | Notes |
| --- | --- | --- |
| `0.1.x` (main) | Yes | Active development and security patches |
