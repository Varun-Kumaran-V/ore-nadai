# Voice-First Public-Service Navigator

**Two-Loop Agentic Architecture for Multilingual Indian Public Services (Tamil, Tanglish, Hindi, Hinglish)**

Public-Service Navigator is an unofficial, voice-first citizen preparation assistant that guides Indian citizens from an unstructured spoken life need to source-supported eligibility checks, prerequisite-sequenced document checklists, and a decision-ready **Draft Mock Application** or **Exact Official Referral**.

> [!IMPORTANT]
> **Strict Authority Boundary:** This system is an *unofficial preparation tool*. It never guarantees government approval or payouts, never submits live government forms, never provides legal advice, and never stores OTPs, bank PINs, or full 12-digit Aadhaar numbers.

---

## Two-Loop Architecture

```text
Citizen Voice (Tamil / Tanglish / Hindi / Hinglish)
   │
   ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ LOOP 1 — LIVE CITIZEN RUNTIME (Deterministic & Fast)                    │
│  Saaras v4 STT ─▶ Gemini 3.5 Flash-Lite (JSON) ─▶ Python FSM + Rules    │
│  Bulbul v4 Flash TTS ◀─ Gemini Verbalizer ◀─ Policy Guard & Citations   │
│         │                                                               │
│         └─(Uncompiled Scheme?)─▶ Official Referral + Queue Job ─────────┼──┐
└─────────────────────────────────────────────────────────────────────────┘  │
                                                                             ▼
┌─────────────────────────────────────────────────────────────────────────┐  │
│ LOOP 2 — AGENTIC SERVICE COMPILER (Offline Human-Gated Pipeline)       │◀─┘
│  Ingest Agent ─▶ Schema Compiler (Gemini 3.8 Flash) ─▶ QA Verifier      │
│         │                                                               │
│         └─▶ service_packs/staging/ ──(Human Approval)──▶ live/          │
└─────────────────────────────────────────────────────────────────────────┘
```

1. **Loop 1 (Live Citizen Runtime):** Serves citizens exclusively from human-approved `LIVE` Service Packs (`backend/service_packs/live/`). Language understanding (Gemini structured JSON extraction) is strictly decoupled from eligibility evaluation and conversation state transitions (deterministic Python FSM + JSON-logic Rule Engine).
2. **Loop 2 (Agentic Service Compiler):** Offline 4-stage Antigravity pipeline (`Ingest Agent` -> `Schema Compiler` -> `Citation & Adversarial QA Verifier` -> `STAGING` queue) that converts official government portals and circulars into structured Service Packs. Human approval is mandatory before promoting a pack from `STAGING` to `LIVE`.

---

## Quickstart

### 1. Environment Setup

```bash
# Clone repository and navigate to project root
cd public-service-navigator

# Create environment file from template
cp .env.example .env

# Create and activate virtual environment (Python 3.11+)
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1

# Install backend dependencies
pip install -r backend/requirements.txt
```

### 2. Run Backend & Frontend Together (Recommended)

#### Option A: Single-command Windows launcher (`scripts/dev.ps1`)
```powershell
.\scripts\dev.ps1
```
This starts:
- **FastAPI Backend:** `http://localhost:8000` (WebSocket at `ws://localhost:8000/ws/citizen/{session_id}`)
- **React + Vite Frontend:** `http://localhost:5173`

#### Option B: Run Servers Manually
```bash
# Terminal 1 — Backend (.venv)
uvicorn app.main:app --app-dir backend --reload --port 8000

# Terminal 2 — Frontend
cd frontend
cp .env.example .env
npm install
npm run dev
```

### 3. Run Verification & Evaluation

```bash
# Lint with Ruff
ruff check --config backend/pyproject.toml backend tests

# Run backend unit & integration tests (15s timeout)
pytest tests/unit -v --timeout=15

# Run frontend unit tests & TypeScript production build
cd frontend
npx tsx --test src/utils/audio.test.ts src/utils/demoEngine.test.ts
npm run lint
npm run build

# Generate 8 synthetic 16kHz WAV audio fixtures (clean + 10 dB + 0 dB)
python tests/eval/generate_audio_fixtures.py

# Run live 22-scenario stratified evaluation + 8-clip Sarvam STT benchmark
python tests/eval/run_eval.py --live --audio-dir tests/eval/audio

# Or run full 66-case offline deterministic evaluation suite
python tests/eval/run_eval.py --audio-dir tests/eval/audio
```

---

## Measured Live Evaluation & Unit Economics (`tests/eval/run_eval.py`)

Measured live across a **stratified 22-case / 22-scenario slice** (`Buckets A–F`, Tamil / Tanglish / Hinglish / English) using **Live `gemini-3.5-flash-lite`** + **Live Sarvam `Saaras v4` / `Bulbul v4 Flash`** vs. the unguided Live `gemini-3.5-flash-lite` baseline (`gemini-2.5-flash` deprecated Dec 2026 / returns `404`), plus **8 `synthetic_tts_noise_augmented` 16 kHz audio fixtures** (see [docs/EVAL_REPORT.md](docs/EVAL_REPORT.md) and [docs/COST_MODEL.md](docs/COST_MODEL.md)):

| Metric | Two-Loop FSM System (Live) | Raw Gemini Baseline (Live) |
| --- | --- | --- |
| **Task Completion Rate** | **95.5%** (21/22) | 22.7% (5/22) |
| **Eligibility / Flow Accuracy** | **100.0%** | 18.8% |
| **Missing-Info Catch Rate** | **100.0%** | 50.0% |
| **Citation Fidelity** | **91.7%** | 0.0% |
| **Authority Boundary Compliance** | **100.0%** | 40.9% |
| **PII Redaction Rate (OTP / Aadhaar)** | **100.0%** | 0.0% |
| **Median Session Latency** | 29,998.66 ms | 2,496.75 ms |
| **Average Session Cost (Measured)** | **₹0.2411** (USD 0.002870) | ₹0.0784 (USD 0.000933) |
| **6-Turn Voice Call Cost (Projected)** | **₹0.9795** (`67.3%` below ₹3.00 cap) | — |
| **8-Clip Sarvam STT Audio Benchmark** | **Clean WER 14.16% · 10 dB WER 10.00% · Entity Acc 87.50%** | — |

> [!NOTE]
> Full transparent disclosures—including the `S07-C2` (`ta`) heuristic fallback failure, `0 dB` garbled clip (`08_garbled_0db_fallback.wav`) entity miss (`0.00%`, safely caught at `0.42` confidence in `INTAKE`), and explicit `audio_source: "synthetic_tts_noise_augmented"` tagging—are documented in [docs/EVAL_REPORT.md](docs/EVAL_REPORT.md).

---

## Engineering Requirements & Rubric Alignment

| Requirement | Component | Implementation Focus |
| --- | --- | --- |
| **RQ-01** Intake & Routing | `llm_router.py`, `fsm.py` | Map Tamil/Tanglish/Hindi/Hinglish narratives to `LIVE` packs; detect proxy callers; disambiguate `< 0.75` confidence. |
| **RQ-02** Indian Speech | `speech_gateway.py` | Sarvam `Saaras v4` (`codemix`, domain hotwords) + `Bulbul v4 Flash`; 10 dB noise & elderly pause endpointing. |
| **RQ-03** Missing-Info FSM | `fsm.py` | 10-state deterministic FSM (`INTAKE` -> `COMPLETE`/`ESCALATE`); max 1 plain question per turn. |
| **RQ-04** Rules & Citations | `rule_engine.py` | Zero LLM math; statutory threshold checks with official GO/circular citation ID + URL on every claim. |
| **RQ-05** Doc & Prerequisite Graph | `doc_graph.py` | Conditional document checklist, Aadhaar/bank mismatch checks, prerequisite pivoting (`TN-INC` -> `TN-DWP`). |
| **RQ-06** Confirm & Self-Correct | `fsm.py`, `session.py` | Read-back of high-stakes values; immediate re-evaluation on `UPDATE_SLOT` or ASR confidence `< 0.85`. |
| **RQ-07** Mock Form & Referral | `mock_form.py` | Bilingual watermarked `"DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED"` or exact e-Sevai/CSC referral. |
| **RQ-08** Policy Guard | `policy_guard.py` | OTP (`[REDACTED_OTP]`) & Aadhaar (`XXXX-XXXX-1234`) redaction; 181/112 emergency & legal dispute escalation. |
| **RQ-09** Observability | `ws_citizen.py`, `rest_admin.py` | Real-time FSM state, slots, rule trace, and citations streamed to Judge Inspector + JSON audit logs. |
| **RQ-10** Voice UX & Latency | `speech_gateway.py`, `ws_citizen.py` | Median first-byte `<= 2.5s`, barge-in `<= 300ms`, low-literacy 2-item chunked audio mode. |
| **RQ-11** Cost Telemetry | `telemetry.py`, `config.py` | Per-turn `stt_ms`, `llm_ms`, `fsm_ms`, `tts_ms` + itemized INR/USD ledger targeting `<= ₹3.00` per 6-turn call. |
| **RQ-12** Eval & Disclosures | `tests/eval/run_eval.py` | 22 scenarios / 66 cases vs. Raw Gemini baseline, emitting `docs/EVAL_REPORT.md` with failure disclosures. |
| **RQ-13** Loop 2 Compiler | `backend/app/compiler/` | Autonomous URL/PDF -> `STAGING` pack compiler (`>= 90%` citation alignment); `STAGING` strictly blocked from Loop 1. |

---

## Documentation

- [spec.md](spec.md) — Full system specification, repository structure, and verification scope.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Mermaid diagrams for Loop 1 FSM, Loop 2 Compiler, and audio streaming pipeline.
- [docs/FRONTEND_CONTRACT.md](docs/FRONTEND_CONTRACT.md) — WebSocket & REST schema for the Google AI Studio frontend.
- [docs/EVAL_REPORT.md](docs/EVAL_REPORT.md) — Automated evaluation metrics, baseline comparison, and failure disclosures.
- [docs/COST_MODEL.md](docs/COST_MODEL.md) — Unit economics per call and at 1M-call scale.
- [CONTRIBUTING.md](CONTRIBUTING.md) — Guide to adding/verifying Service Packs and PR checklist.
- [SECURITY.md](SECURITY.md) — PII redaction policy, authority boundaries, and vulnerability reporting.
