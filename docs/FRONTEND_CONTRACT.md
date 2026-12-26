# Frontend Integration Contract (Google AI Studio Build)

This document defines the exact **WebSocket**, **REST API**, **FSM state**, and **CORS** contract exposed by the FastAPI backend (`backend/app/main.py`) for the React + TypeScript + WebAudio frontend.

---

## 1. Base URLs & CORS

- **REST Base URL (local dev):** `http://localhost:8000`
- **WebSocket Endpoint:** `ws://localhost:8000/ws/citizen/{session_id}`
- **CORS (`CORSMiddleware`):** Configured in `backend/app/config.py` (`Settings.cors_origins`), allowing `http://localhost:3000`, `http://localhost:5173`, `https://aistudio.google.com`, and `*` in development (`allow_credentials=true`, `allow_methods=["*"]`, `allow_headers=["*"]`).

---

## 2. All FSM States (`FSMState`)

| State | UI Meaning |
| --- | --- |
| `INTAKE` | Initial greeting / listening for citizen life need |
| `DISAMBIGUATE` | Show candidate Service Pack quick-tap buttons |
| `SLOT_FILL` | Display current question (max 1 question/turn) + slot progress |
| `CONFIRM` | Read-back confirmation card for high-stakes values (age, income, district) |
| `ELIGIBILITY_EVAL` | Deterministic RuleEngine verdict (`ELIGIBLE` / `INELIGIBLE` / `PROVISIONAL`) |
| `DOC_CHECK` | Personalized conditional document checklist + rejection warnings |
| `PREREQUISITE_PLAN` | Ordered `Step 1 -> Step 2` pivot card (e.g., `TN-INC` before `TN-DWP`) |
| `MOCK_FORM_OR_REFERRAL` | Watermarked `"DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED"` or official referral |
| `TRUST_SIDEBAR` | Non-blocking privacy/authority explanation overlay with "Resume" button |
| `MULTIMODAL_FALLBACK` | Triggered when `retry_count >= 2` garbled ASR turns; show text input & tap chips |
| `ESCALATE` | Policy/legal/adversarial refusal + referral (`15100` / `1100`) |
| `EMERGENCY_ESCALATE` | High-priority red emergency banner with `181` (Women) & `112` (Emergency) |
| `COMPLETE` | Final summary & downloadable audit / draft form state |

---

## 3. WebSocket Envelope Contract

All WebSocket messages are JSON objects.

### Client -> Server (`ClientEvent`)

```json
{
  "event_type": "<WSEventType>",
  "session_id": "sess-123",
  "payload": {}
}
```

#### 3.1 `audio_chunk`
Streams citizen audio to Sarvam `Saaras v4` (`codemix` + active Service Pack hotwords).
```json
{
  "event_type": "audio_chunk",
  "session_id": "sess-123",
  "payload": {
    "audio_base64": "<base64-encoded WAV/PCM16 bytes>",
    "language": "tanglish",
    "tts_enabled": true,
    "mock_transcript": "optional test override when MOCK_SPEECH_MODE=true",
    "mock_confidence": 0.95
  }
}
```

#### 3.2 `text_input`
Submits typed citizen text (multimodal fallback or chat mode).
```json
{
  "event_type": "text_input",
  "session_id": "sess-123",
  "payload": {
    "text": "My mother is a widow aged 52 in Madurai earning 5000 per month",
    "language": "tanglish",
    "low_literacy_mode": false,
    "tts_enabled": false
  }
}
```

#### 3.3 `update_slot`
Mid-journey self-correction (`UPDATE_SLOT`), triggering immediate deterministic RuleEngine + DocumentGraph recomputation.
```json
{
  "event_type": "update_slot",
  "session_id": "sess-123",
  "payload": {
    "slots": {
      "annual_household_income": { "value": 7000, "unit": "monthly" }
    },
    "tts_enabled": false
  }
}
```

#### 3.4 `cancel_tts` (alias: `barge_in`)
Immediately cancels active TTS synthesis/streaming (`<= 300 ms`) when the citizen interrupts.
```json
{
  "event_type": "cancel_tts",
  "session_id": "sess-123",
  "payload": {}
}
```

#### 3.5 `set_preferences`
Updates language (`ta`, `tanglish`, `hi`, `hinglish`, `en`) or `low_literacy_mode` (`true` enables 2-item chunked document audio playback).
```json
{
  "event_type": "set_preferences",
  "session_id": "sess-123",
  "payload": {
    "language": "ta",
    "low_literacy_mode": true
  }
}
```

#### `status_photo`
Sends a photo of a status page or SMS. The server reads the status, month and return code from it.
```json
{
  "event_type": "status_photo",
  "session_id": "sess-123",
  "payload": {
    "image_base64": "<base64-encoded JPEG>",
    "mime_type": "image/jpeg",
    "tts_enabled": true
  }
}
```

---

### Server -> Client (`ServerEvent`)

```json
{
  "event_type": "<WSEventType>",
  "session_id": "sess-123",
  "state": "SLOT_FILL",
  "payload": {}
}
```

#### 3.6 `session_restored` (Sent automatically on connect / reconnect)
```json
{
  "event_type": "session_restored",
  "session_id": "sess-123",
  "state": "SLOT_FILL",
  "payload": {
    "restored": true,
    "turn_count": 3,
    "language": "tanglish",
    "low_literacy_mode": false,
    "active_pack_id": "TN-DWP",
    "proxy_mode": true,
    "slots": {
      "applicant_age": {
        "name": "applicant_age",
        "value": 52,
        "unit": null,
        "status": "candidate",
        "confidence": 0.95,
        "source_turn": 2,
        "high_stakes": true
      }
    },
    "last_eligibility": null,
    "last_doc_plan": null,
    "last_mock_form": null
  }
}
```

#### 3.7 `transcript` (Emitted after `audio_chunk` STT)
```json
{
  "event_type": "transcript",
  "session_id": "sess-123",
  "state": "INTAKE",
  "payload": {
    "transcript": "Enga amma widow pension venum, Aadhaar XXXX-XXXX-9012",
    "language": "tanglish",
    "confidence": 0.94,
    "stt_ms": 210.4
  }
}
```

#### 3.8 `assistant_response`
```json
{
  "event_type": "assistant_response",
  "session_id": "sess-123",
  "state": "MOCK_FORM_OR_REFERRAL",
  "payload": {
    "text": "Good news: based on your inputs, your profile is ELIGIBLE for Tamil Nadu Destitute Widow Pension Scheme...",
    "response_intent": "mock_form_and_checklist",
    "language": "tanglish",
    "active_pack_id": "TN-DWP",
    "citations": ["TN-SWD-DWP-01", "TN-SWD-DWP-02", "TN-SWD-DWP-03", "TN-SWD-DWP-04"],
    "eligibility_verdict": "ELIGIBLE",
    "doc_plan": {
      "required_documents": [],
      "expired_document_ids": [],
      "prerequisite_pack_ids": [],
      "steps": [],
      "warnings": []
    },
    "mock_form": {
      "watermark": "DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED",
      "official_submission": false,
      "form_id": "MOCK-TN-DWP-01",
      "pack_id": "TN-DWP",
      "fields": [],
      "operator_handoff_card": {},
      "referrals": {}
    },
    "audio_chunks_plan": [["Aadhaar Card", "Husband's Death Certificate"]],
    "boundary_violations_blocked": []
  }
}
```

#### 3.9 `audio_out`
```json
{
  "event_type": "audio_out",
  "session_id": "sess-123",
  "state": "SLOT_FILL",
  "payload": {
    "audio_base64": "<base64 WAV audio>",
    "format": "audio/wav",
    "cache_hit": true,
    "char_count": 64
  }
}
```

#### 3.10 `tts_cancelled`
```json
{
  "event_type": "tts_cancelled",
  "session_id": "sess-123",
  "state": "SLOT_FILL",
  "payload": {
    "cancelled": true
  }
}
```

#### 3.11 `inspector_debug` (Judge Inspector live stream)
```json
{
  "event_type": "inspector_debug",
  "session_id": "sess-123",
  "state": "ELIGIBILITY_EVAL",
  "payload": {
    "session_id": "sess-123",
    "turn_index": 5,
    "fsm_state": "MOCK_FORM_OR_REFERRAL",
    "active_pack_id": "TN-DWP",
    "proxy_mode": true,
    "caller_role": "caller",
    "slots": {},
    "rule_trace": [
      {
        "rule_id": "TN-DWP-INCOME-CAP",
        "rule_kind": "inclusion",
        "description": "Annual household income must be <= INR 72,000.",
        "slot": "annual_household_income",
        "operator": "lte",
        "expected_value": 72000,
        "actual_value": 60000.0,
        "outcome": "PASS",
        "citation_id": "TN-SWD-DWP-03"
      }
    ],
    "citations": ["TN-SWD-DWP-01", "TN-SWD-DWP-03"],
    "latency_ms": {
      "stt_ms": 210.4,
      "llm_ms": 340.1,
      "fsm_ms": 2.3,
      "tts_ms": 1.2,
      "total_ms": 554.0
    },
    "cost_inr": 0.0185,
    "cost_usd": 0.00022,
    "guard_events": ["aadhaar"]
  }
}
```

#### 3.12 `error`
```json
{
  "event_type": "error",
  "session_id": "sess-123",
  "state": "INTAKE",
  "payload": {
    "error": "invalid_client_event",
    "details": "..."
  }
}
```

---

## 4. REST Admin & Judge Inspector Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Returns `status`, `env`, `currency`, and `mock_speech_mode`. |
| `GET` | `/api/admin/packs` | Lists `live[]` pack summaries, `staging[]` pack IDs, and `queue[]` demand jobs. |
| `GET` | `/api/admin/packs/{pack_id}` | Returns full `LIVE` Service Pack JSON (`404` for `STAGING` packs). |
| `GET` | `/api/admin/telemetry` | Returns aggregated `total_sessions`, `total_turns`, `avg_total_ms`, `median_total_ms`, `total_cost_inr`, `total_cost_usd`, `cache_hit_rate`. |
| `GET` | `/api/admin/sessions/{session_id}/audit` | Returns full redacted session state, FSM `audit_trail`, `telemetry_turns[]`, and total INR/USD cost. |
| `POST` | `/api/admin/cache/prewarm` | Pre-warms static Tamil/Hindi/English welcome prompts in `backend/cache/tts/`. |
| `GET` | `/admin/compiler/queue` (also `/api/admin/compiler/queue`) | Returns Loop 2 citizen demand-signal queue (`QUEUED -> COMPILING -> STAGING -> LIVE`). |
| `POST` | `/admin/compiler/compile` (also `/api/admin/compiler/compile`) | Compiles official URL/text (`pack_id`, `service_name`, `source_url`, optional `raw_text`, `job_id`) into `STAGING` after QA gate. |
| `GET` | `/admin/compiler/staging` (also `/api/admin/compiler/staging`) | Lists all `STAGING` Service Packs with full JSON, citation proof, and 10-case QA report. |
| `POST` | `/admin/compiler/approve/{pack_id}` (also `/api/admin/compiler/approve/{pack_id}`) | One-click promotion of a QA-passed pack from `STAGING` to `LIVE`. |
