# Security & Citizen Safety Policy

## 1. Non-Negotiable Citizen Data & Authority Rules

Public-Service Navigator is an **unofficial citizen preparation tool**. Because it handles vulnerable citizens' life circumstances and government scheme inquiries, all contributors and deployments MUST enforce the following safeguards in `backend/app/core/policy_guard.py` and across the stack:

### Zero-OTP & Zero-Full-Aadhaar Rule
- **Never store, log, or echo One-Time Passwords (OTPs) or bank PINs.** Any spoken or typed 4–8 digit OTP/PIN detected by `policy_guard.py` must be immediately redacted to `[REDACTED_OTP]` before persistence, telemetry logging, or LLM context forwarding.
- **Never store or log full 12-digit Aadhaar numbers.** Any 12-digit Aadhaar sequence (with or without spaces/hyphens) must be masked immediately to `XXXX-XXXX-1234` (retaining at most the last 4 digits if needed for session continuity, or redacted entirely in audit logs).
- **Audio & Transcript Retention:** Raw citizen audio buffers are processed transiently in memory; telemetry stores only redacted slot summaries, FSM transitions, latency metrics, and itemized cost records.

### Strict Authority Boundaries
- The assistant must **never** claim official government approval, guarantee benefit payouts, or impersonate a government official or portal.
- The assistant must **never** submit real government forms or call live government submission APIs. Generated forms are strictly watermarked `"DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED"`.
- The assistant must **never** provide legal advice or coach citizens to falsify income, marital status, or landholding details.
- **High-Risk Escalations:** Legal disputes (e.g., missing spouse cases, active court proceedings) and domestic violence or safety emergencies must trigger an immediate transition to `ESCALATE` with verified national helpline numbers (`181` Women Helpline, `112` Emergency Response).

### Loop 1 / Loop 2 Isolation
- Citizens in **Loop 1** may **only** be served from human-approved Service Packs in `backend/service_packs/live/`.
- Unapproved outputs from **Loop 2** (`backend/service_packs/staging/`) are strictly blocked from live citizen sessions until verified by a human reviewer.

---

## 2. Reporting a Vulnerability

If you discover a security issue, PII leakage vector, prompt injection bypass, or rule-engine flaw:

1. **Do NOT open a public GitHub issue** with exploit payloads or unredacted citizen data.
2. Report privately via GitHub Security Advisories (**Security -> Advisories -> Report a vulnerability**) or email the maintainers directly with:
   - Affected component (e.g., `policy_guard.py`, `ws_citizen.py`, `schema_compiler.py`)
   - Steps to reproduce or test case ID
   - Impact assessment (PII exposure, authority boundary violation, or RCE/injection)
3. We aim to acknowledge reports within **48 hours** and provide a remediation plan within **7 days**.

## 3. Supported Versions

| Version | Supported | Notes |
| --- | --- | --- |
| `0.1.x` (main) | Yes | Active development and security patches |
