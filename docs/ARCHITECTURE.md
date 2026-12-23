# Architecture Overview

Public-Service Navigator separates **real-time deterministic citizen guidance (Loop 1)** from **offline agentic scheme compilation (Loop 2)**. This guarantees low latency, zero hallucinated eligibility rules, strict citation grounding, and full auditability.

---

## 1. Loop 1: Live Citizen Deterministic FSM

Loop 1 never delegates eligibility decisions or flow control to an LLM. Gemini handles **unstructured multilingual extraction** and **empathetic verbalization**, while `fsm.py`, `rule_engine.py`, `doc_graph.py`, and `policy_guard.py` control state transitions and statutory evaluation.

```mermaid
stateDiagram-v2
    [*] --> INTAKE
    INTAKE --> DISAMBIGUATE : Confidence < 0.75 or multiple schemes
    INTAKE --> SLOT_FILL : Scheme matched (LIVE pack)
    INTAKE --> ESCALATE : Emergency (181/112) / legal dispute / adversarial
    INTAKE --> MOCK_FORM_OR_REFERRAL : Uncompiled scheme (queue Loop 2 job)

    DISAMBIGUATE --> SLOT_FILL : User selects scheme
    DISAMBIGUATE --> INTAKE : User clarifies need

    SLOT_FILL --> SLOT_FILL : Next missing mandatory slot (1 question/turn)
    SLOT_FILL --> CONFIRM : All mandatory slots filled or unknown_by_user
    SLOT_FILL --> ESCALATE : Safety trigger or prompt injection

    CONFIRM --> SLOT_FILL : Mid-journey UPDATE_SLOT correction
    CONFIRM --> ELIGIBILITY_EVAL : Citizen confirms high-stakes numbers

    ELIGIBILITY_EVAL --> DOC_CHECK : Eligible or provisional guidance
    ELIGIBILITY_EVAL --> MOCK_FORM_OR_REFERRAL : Ineligible (redirect + official link)

    DOC_CHECK --> PREREQUISITE_PLAN : Missing prerequisite scheme (e.g. TN-INC)
    DOC_CHECK --> MOCK_FORM_OR_REFERRAL : Docs checked & sequenced

    PREREQUISITE_PLAN --> SLOT_FILL : Pivot to prerequisite pack (carry shared slots)
    PREREQUISITE_PLAN --> MOCK_FORM_OR_REFERRAL : Action plan finalized

    MOCK_FORM_OR_REFERRAL --> COMPLETE : Watermarked draft or e-Sevai referral delivered
    COMPLETE --> [*]
    ESCALATE --> [*]
```

---

## 2. Loop 2: Agentic Service Compiler (Offline Pipeline)

When citizens ask for an unsupported scheme (or administrators submit an official URL/PDF circular), Loop 2 compiles a structured Service Pack into `backend/service_packs/staging/`. **Packs in `staging/` are strictly blocked from Loop 1** until a human reviewer verifies citations and promotes them to `backend/service_packs/live/`.

```mermaid
flowchart LR
    Q["Demand Queue<br/>(service_packs/queue.json)"] --> ING["1. Ingest Agent<br/>(ingest_agent.py)<br/>Fetch Official Portal / PDF"]
    ADMIN["Admin URL / Circular<br/>(POST /api/admin/compile)"] --> ING

    ING --> COMP["2. Schema Compiler Agent<br/>(schema_compiler.py)<br/>Gemini 2.5 Pro -> ServicePack JSON"]
    COMP --> QA["3. Citation & Adversarial QA<br/>(qa_verifier.py)<br/>Grounding >= 90% + Synthetic Cases"]

    QA -- "Fails QA Gate" --> FAIL["Quarantine / Retry<br/>Log Citation Gaps"]
    QA -- "Passes QA Gate" --> STG["4. STAGING Queue<br/>(service_packs/staging/)<br/>Blocked from Loop 1"]

    STG --> REV{"Human Admin<br/>Approval?"}
    REV -- "Approved" --> LIVE["LIVE Service Packs<br/>(service_packs/live/)<br/>Served by Loop 1"]
    REV -- "Rejected" --> COMP
```

---

## 3. Real-Time Audio Streaming & Barge-In Pipeline

The WebSocket gateway (`ws_citizen.py`) coordinates streaming audio, barge-in cancellation (`<= 300 ms`), PII redaction, deterministic FSM evaluation, and cached/streamed TTS playback.

```mermaid
sequenceDiagram
    autonumber
    participant C as Citizen Browser (WebAudio)
    participant WS as FastAPI WS (ws_citizen.py)
    participant STT as Sarvam Saaras v4 (codemix)
    participant PG as Policy Guard (policy_guard.py)
    participant LLM as Gemini 2.5 Flash (llm_router.py)
    participant FSM as Deterministic FSM & Rules
    participant TTS as Sarvam Bulbul v4 Flash + Cache

    C->>WS: Binary PCM/WebM audio chunks + lang preference
    WS->>STT: Stream audio + per-service domain hotwords
    STT-->>WS: Partial / Final transcript + ASR confidence

    Note over C,WS: If citizen speaks during playback -> cancel TTS stream <= 300ms

    WS->>PG: Scan transcript (redact OTP / 12-digit Aadhaar, check 181/112)
    alt Emergency or Policy Escalation
        PG-->>FSM: Force ESCALATE state
    else Safe Input
        WS->>LLM: Extract intent + typed slots (structured JSON)
        LLM-->>FSM: Candidate slot updates
        FSM->>FSM: Validate transitions, rule_engine.py, doc_graph.py
        FSM-->>LLM: Allowed response spec + citations (1 question max)
        LLM-->>WS: Target-language response text
    end

    WS->>TTS: Check static cache -> else stream Bulbul v4 Flash (Indian numerals)
    TTS-->>WS: Audio chunks + telemetry (stt_ms, llm_ms, fsm_ms, tts_ms)
    WS-->>C: Audio stream + UI card + Judge Inspector debug event
```

---

## 4. Module Responsibilities

- **`backend/app/models/`**: Pydantic v2 schemas for Service Packs (`service_pack.py`), FSM sessions (`session.py`), and WebSocket/REST payloads (`protocol.py`).
- **`backend/app/core/`**: Deterministic runtime (`fsm.py`, `rule_engine.py`, `doc_graph.py`, `policy_guard.py`, `telemetry.py`). Zero LLM math; full auditability.
- **`backend/app/services/`**: External I/O adapters (`speech_gateway.py`, `llm_router.py`, `mock_form.py`).
- **`backend/app/compiler/`**: Loop 2 offline compilation (`ingest_agent.py`, `schema_compiler.py`, `qa_verifier.py`, `registry.py`).
- **`backend/app/api/`**: Transport layer (`ws_citizen.py` for Loop 1 real-time voice, `rest_admin.py` for Judge Inspector & Loop 2 management).
