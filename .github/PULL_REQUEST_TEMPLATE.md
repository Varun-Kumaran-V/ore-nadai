## Summary
Describe what this PR implements or fixes and which requirement(s) (`RQ-01`–`RQ-13`) or Milestone it addresses.

## Type of Change
- [ ] Loop 1 Runtime (`fsm.py`, `rule_engine.py`, `doc_graph.py`, `policy_guard.py`)
- [ ] Speech / LLM Services (`speech_gateway.py`, `llm_router.py`, `mock_form.py`)
- [ ] Loop 2 Service Compiler (`backend/app/compiler/`)
- [ ] Service Pack JSON (`backend/service_packs/`)
- [ ] Tests / Evaluation (`tests/`)
- [ ] Documentation (`README.md`, `docs/`)

## Safety & Authority Checklist
- [ ] Zero LLM math: eligibility thresholds remain purely deterministic in `rule_engine.py`.
- [ ] Authority boundary respected: no official approval claims or live form submission.
- [ ] PII safeguards intact: OTPs (`[REDACTED_OTP]`) and 12-digit Aadhaar (`XXXX-XXXX-1234`) redacted.
- [ ] Loop 1 isolation preserved: `staging/` packs cannot be served to citizens directly.

## Verification
- [ ] `ruff check backend tests` passes with zero errors
- [ ] `pytest tests/unit` passes
- [ ] Service Pack JSON files validate against `ServicePack` schema
