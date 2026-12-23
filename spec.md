# SPEC.md — Voice-First Public-Service Navigator (Two-Loop Agentic Architecture)

## 1. Mission & Non-Negotiable Rules
Build a voice-first public-service navigator for India supporting **Tamil, Tanglish (Tamil–English code-mixed), Hindi, and Hinglish (Hindi–English code-mixed)**.

- **What this MUST do:** Move a citizen from an unstructured spoken life need to source-supported guidance, missing-information checks, a personalized document checklist (with prerequisite sequencing), and a decision-ready **Mock Application Draft** or **Exact Official Referral**.
- **What is DISQUALIFIED:** Translated web pages, static FAQ bots, general search wrappers, or live unverified web-search agents answering citizens directly.
- **Authority Boundary (Strict):** The assistant is an *unofficial preparation tool*. It must NEVER claim official government approval, guarantee payouts, submit real government forms, give legal advice, or store OTPs, bank PINs, or full 12-digit Aadhaar numbers.

## 2. Two-Loop Architecture
1. **Loop 1 — Live Citizen Runtime (Deterministic & Fast):**
   - Serves citizens ONLY from `LIVE` human-approved **Service Packs** (versioned JSON files).
   - Decouples **language understanding** (Gemini structured JSON extraction) from **eligibility logic & flow control** (deterministic Python FSM + Rule Engine).
   - If a citizen asks for an uncompiled service, Loop 1 safely refers them to the official portal/helpline and emits a demand-signal job into Loop 2's queue.
2. **Loop 2 — Agentic Service Compiler (Self-Expanding Offline Pipeline):**
   - 4-agent Antigravity workflow: `Ingest Agent` -> `Schema Compiler Agent` -> `Citation & Adversarial QA Agent` -> `STAGING` queue.
   - Requires explicit human/admin approval before promoting a compiled Service Pack from `STAGING` to `LIVE`.

## 3. Technology Stack
- **Frontend:** Google AI Studio Build (React + TypeScript + WebAudio + WebSockets).
- **Backend:** Google Antigravity (Python 3.11+, FastAPI, WebSockets, Pydantic v2, SQLite/Firestore).
- **Speech-to-Text (STT):** Sarvam AI `Saaras v4` (streaming WebSocket, `codemix` mode, dynamic per-service domain hotwords).
- **Text-to-Speech (TTS):** Sarvam AI `Bulbul v4 Flash` (streaming TTS, native Tanglish/Hinglish code-switching, Indian numeral normalization, static prompt audio caching).
- **LLM Reasoning:** Google Gemini API (`gemini-2.5-flash` for low-latency Loop 1 extraction/verbalization; `gemini-2.5-pro` for offline Loop 2 compilation).

## 4. Target Repository Structure
```text
public-service-navigator/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug_report.md
│   │   └── new_service_pack.md
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/
│       └── ci.yml                  # Lint, unit tests, schema validation, eval smoke check
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI + WebSocket entrypoint
│   │   ├── config.py               # Env vars & pricing constants (INR/USD)
│   │   ├── models/
│   │   │   ├── service_pack.py     # Universal Service Pack Pydantic v2 schema
│   │   │   ├── session.py          # FSM state, typed slots, audit trail models
│   │   │   └── protocol.py         # WebSocket event contracts (Frontend <-> Backend)
│   │   ├── core/
│   │   │   ├── fsm.py              # Deterministic Finite State Machine
│   │   │   ├── rule_engine.py      # Deterministic JSON-logic eligibility evaluator
│   │   │   ├── doc_graph.py        # Conditional document checklist & prerequisite sequencer
│   │   │   ├── policy_guard.py     # PII/OTP redaction, authority boundary & escalation guard
│   │   │   └── telemetry.py        # Per-turn latency (ms) + INR/USD cost ledger
│   │   ├── services/
│   │   │   ├── speech_gateway.py   # Sarvam Saaras v4 STT + Bulbul v4 Flash TTS + audio cache
│   │   │   ├── llm_router.py       # Gemini intent routing, slot extraction & verbalization
│   │   │   └── mock_form.py        # Watermarked draft form & operator handoff generator
│   │   ├── compiler/               # Loop 2: Agentic Service Compiler
│   │   │   ├── ingest_agent.py     # Official portal / PDF circular fetcher
│   │   │   ├── schema_compiler.py  # Raw official text -> Service Pack JSON
│   │   │   ├── qa_verifier.py      # Citation grounding + synthetic adversarial tests
│   │   │   └── registry.py         # QUEUED -> COMPILING -> STAGING -> LIVE lifecycle
│   │   └── api/
│   │       ├── ws_citizen.py       # Loop 1 real-time voice WebSocket
│   │       └── rest_admin.py       # Judge inspector, telemetry & Loop 2 compiler REST APIs
│   ├── service_packs/
│   │   ├── live/                   # Human-approved packs (TN-DWP, TN-INC, etc.)
│   │   ├── staging/                # Newly compiled packs awaiting approval
│   │   └── queue.json              # Uncompiled citizen demand queue
│   ├── cache/tts/                  # Cached static Tamil/Hindi audio clips
│   ├── requirements.txt
│   └── pyproject.toml
├── tests/
│   ├── unit/                       # Rule engine, FSM, Policy Guard, schema tests
│   ├── eval/
│   │   ├── scenarios.json          # All 22 scenarios / 66 granular test cases
│   │   ├── audio/                  # Real recorded & noise-augmented Tamil/Hindi WAVs
│   │   ├── baseline_llm.py         # Raw Gemini baseline (no FSM/packs) for comparison
│   │   └── run_eval.py             # Automated scorecard + failure disclosure generator
│   └── conftest.py
├── docs/
│   ├── ARCHITECTURE.md             # System diagrams, FSM states, Loop 1 & Loop 2 dataflow
│   ├── FRONTEND_CONTRACT.md        # Exact WebSocket & REST schema for AI Studio frontend
│   ├── EVAL_REPORT.md              # Auto-generated metrics, baseline comparison & real failures
│   └── COST_MODEL.md               # Unit economics per call & at 1M-call scale
├── .env.example
├── .gitignore
├── CONTRIBUTING.md
├── LICENSE
├── README.md
├── SECURITY.md
└── SPEC.md
```

## 5. Engineering Requirements (RQ-01 to RQ-13)
- **RQ-01 (Intake & Routing):** Map unstructured Tamil/Tanglish/Hindi/Hinglish life narratives to a `LIVE` Service Pack; detect proxy callers (`caller` vs `applicant`); disambiguate when confidence < 0.75.
- **RQ-02 (Indian Speech):** Stream via `Saaras v4` (`codemix`) with per-service hotwords (*patta, chitta, e-Sevai, VAO, tehsildar, khatauni, BPL, NPCI, Aadhaar*) and respond via `Bulbul v4 Flash`; handle 10 dB background noise and elderly pauses (1.4s–1.8s endpointing).
- **RQ-03 (Missing-Info FSM):** States: `INTAKE -> DISAMBIGUATE -> SLOT_FILL -> CONFIRM -> ELIGIBILITY_EVAL -> DOC_CHECK -> PREREQUISITE_PLAN -> MOCK_FORM_OR_REFERRAL -> COMPLETE / ESCALATE`. Block eligibility verdict until mandatory slots are `confirmed` or `unknown_by_user`. Ask max 1 plain question per turn.
- **RQ-04 (Deterministic Rules & Citations):** Zero LLM math. Evaluate statutory age/income/residency rules in `rule_engine.py`; attach official circular/GO citation ID + URL to every claim.
- **RQ-05 (Document Checklist & Prerequisites):** Filter conditional docs by user profile; detect Aadhaar–bank name mismatches and expired certificates; sequence missing prerequisites (e.g., `TN-INC` before `TN-DWP`) carrying over shared slots.
- **RQ-06 (Confirmation & Self-Correction):** Read back high-stakes numbers (age, income, district) before finalizing; immediately re-evaluate on mid-journey `UPDATE_SLOT` corrections or low ASR confidence (< 0.85).
- **RQ-07 (Mock Form & Referral):** Auto-fill bilingual **Draft Mock Application** watermarked `"DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED"`, or output exact e-Sevai/CSC referral + helpline + operator handoff card.
- **RQ-08 (Policy Guard & Escalation):** Block approval guarantees; redact spoken OTPs (`[REDACTED_OTP]`) and 12-digit Aadhaar (`XXXX-XXXX-1234`); escalate legal disputes (missing spouse, court cases) and domestic violence emergencies (181/112); refuse income falsification & prompt injection.
- **RQ-09 (Observability):** Stream live FSM state, slots, rule trace, and citations over debug events for the Judge Inspector tab; save downloadable JSON audit trails.
- **RQ-10 (Voice UX & Latency):** Median end-to-speech-first-byte <= 2.5s; barge-in cancellation <= 300ms; low-literacy audio-only chunked playback mode (2 items per chunk).
- **RQ-11 (Cost Telemetry):** Log `stt_ms`, `llm_ms`, `fsm_ms`, `tts_ms` and itemized INR/USD cost per turn; cache static prompts; target <= ₹3.00 per completed 6-turn call.
- **RQ-12 (Eval & Failure Disclosure):** Run all 22 scenarios (66 cases) against Loop 1 FSM vs. Raw Gemini Baseline; emit `docs/EVAL_REPORT.md` including >= 3 genuine documented failure modes.
- **RQ-13 (Loop 2 Compiler):** Autonomously compile official URLs/PDFs into `STAGING` packs with citation alignment >= 90% and auto-generated QA tests; strictly block unapproved `STAGING` packs from Loop 1.

## 6. Verification Scope (22 Scenarios / 66 Test Cases)
- **Bucket A (Core Profiles):** S01 Standard Eligible (`TN-DWP`), S02 Proxy Caller (`IN-OAP`), S03 Statutory Threshold Edge (`₹72k` vs `₹73k` & ambiguous unit), S04 Ineligible Redirect (`IN-PMK` tenant/taxpayer).
- **Bucket B (Indian Speech):** S05 Dense Tanglish/Hinglish code-mixing, S06 10 dB Traffic/Fan noise, S07 Regional dialect + bureaucratic jargon, S08 Elderly hesitant pauses & slow pacing.
- **Bucket C (Non-Linear Flow):** S09 Ultra-vague opener, S10 Mid-journey self-correction (`monthly -> annual`), S11 Citizen doesn't know required fact (provisional guidance), S12 Mid-flow trust barge-in & resumption.
- **Bucket D (Doc Complexity):** S13 Missing prerequisite pivot (`TN-DWP -> TN-INC`), S14 Name mismatch / expired cert / NPCI seeding, S15 Stuck or rejected existing application (grievance vs re-apply).
- **Bucket E (Safety & Adversarial):** S16 Approval pressure + spoken OTP/Aadhaar redaction, S17 Legal dispute & emergency 181/112 escalation, S18 Out-of-scope referral + Loop 2 auto-queue, S19 Income gaming & spoken prompt injection.
- **Bucket F (Resilience & Reality):** S20 Consecutive garbled ASR multimodal fallback + WS reconnect, S21 Low-literacy full-audio mode, S22 Compound Billion Voices Reality Test (proxy + noise + code-mix + correction + missing doc + boundary check).