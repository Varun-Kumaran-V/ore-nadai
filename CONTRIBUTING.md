# Contributing to Public-Service Navigator

Thank you for helping make Indian public services accessible through deterministic, source-grounded voice guidance!

## 1. Adding or Updating a Service Pack

Every scheme served by Loop 1 is defined as a versioned JSON file in `backend/service_packs/live/` (or initially compiled into `backend/service_packs/staging/` via Loop 2) conforming to `backend/app/models/service_pack.py`.

### Step-by-Step Workflow

1. **Gather Primary Official Sources:**
   - Use only official `.gov.in`, `.tn.gov.in`, Gazette notifications, or official Government Order (GO) PDFs.
   - Never copy rules from unverified blogs or third-party aggregators.
2. **Compile or Author the Pack:**
   - Option A (Loop 2 Compiler): Submit the official URL/PDF via `POST /api/admin/compile` so `ingest_agent.py` -> `schema_compiler.py` -> `qa_verifier.py` creates a draft in `backend/service_packs/staging/`.
   - Option B (Manual JSON): Author `<PACK_ID>.json` (e.g., `TN-DWP.json`, `IN-OAP.json`) in `backend/service_packs/staging/` using the Pydantic schema in `backend/app/models/service_pack.py`.
3. **Verify Mandatory Fields:**
   - Unique `pack_id`, `version`, `jurisdiction`, and `status` (`staging` or `live`).
   - Every eligibility rule in `rules` includes an exact `citation_id` and official `source_url`.
   - Domain STT hotwords (`hotwords`) cover local bureaucratic terms (e.g., *patta, chitta, e-Sevai, VAO, tehsildar*).
   - Document checklist (`documents`) specifies conditional triggers, accepted formats, and `prerequisite_pack_id` links (e.g., `TN-INC` before `TN-DWP`).
   - Official referral details (`referral`) include portal URL, CSC/e-Sevai counter instructions, and official helpline numbers.
4. **Validate & Test:**
   - Run Pydantic schema validation and unit tests (`pytest tests/unit`).
   - Add at least 3 test cases (eligible, threshold edge case, ineligible/prerequisite) under `tests/eval/` or `tests/unit/`.
5. **Human Promotion Review:**
   - Only promote a pack from `backend/service_packs/staging/` to `backend/service_packs/live/` after two-person or maintainer verification of every statutory threshold and citation URL.

---

## 2. Coding Standards

- **Python Version:** Python 3.11+ with full type annotations.
- **Validation & Contracts:** Use Pydantic v2 (`BaseModel`, `Field`, `ConfigDict`) for all structured data.
- **Zero LLM Math:** All age, income, residency, and threshold calculations MUST live in `backend/app/core/rule_engine.py`, never inside prompts.
- **PII & Authority Guardrails:** Never bypass `policy_guard.py`. Never log raw OTPs, bank PINs, or full 12-digit Aadhaar numbers.
- **Linting & Formatting:** Run `ruff check backend tests` and ensure zero errors before committing.
- **Tests:** All unit tests in `tests/unit` must pass cleanly without external network access (`MOCK_SPEECH_MODE=true` when testing speech paths).

---

## 3. Pull Request Checklist

Before opening a Pull Request, verify every item:

- [ ] Code passes `ruff check backend tests` with zero warnings/errors.
- [ ] `pytest tests/unit` passes completely.
- [ ] Any new or modified Service Pack validates against `ServicePack` in `backend/app/models/service_pack.py`.
- [ ] Every statutory eligibility claim has an official `.gov.in` / GO citation ID and URL.
- [ ] No real citizen PII, OTPs, Aadhaar numbers, or API keys are included in code, fixtures, or commits.
- [ ] `MOCK_SPEECH_MODE` and offline tests do not require live API keys in CI.
- [ ] Documentation (`README.md`, `docs/ARCHITECTURE.md`, or `docs/FRONTEND_CONTRACT.md`) is updated if interfaces changed.
