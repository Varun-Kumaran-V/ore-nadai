---
name: Bug Report
about: Report a defect in Loop 1 runtime, speech pipeline, policy guard, or Loop 2 compiler
title: "[BUG] "
labels: ["bug"]
assignees: ""
---

## Summary
A clear and concise description of the bug.

## Affected Component
- [ ] Loop 1 FSM / Rule Engine (`backend/app/core/`)
- [ ] Speech Gateway (Sarvam STT / TTS) (`backend/app/services/speech_gateway.py`)
- [ ] LLM Router (`backend/app/services/llm_router.py`)
- [ ] Policy Guard / PII Redaction (`backend/app/core/policy_guard.py`)
- [ ] Loop 2 Service Compiler (`backend/app/compiler/`)
- [ ] Service Pack JSON (`backend/service_packs/`)
- [ ] WebSocket / REST API (`backend/app/api/`)

## Reproduction Steps
1. Language / Code-mix mode (Tamil / Tanglish / Hindi / Hinglish):
2. Service Pack ID (if applicable):
3. Input utterance or API payload (redact any real PII!):
4. Observed FSM state / response:

## Expected Behavior
What should have happened according to `README.md`?

## Logs / Telemetry
Paste relevant redacted logs, traceback, or evaluation scenario ID (e.g., `S03`, `S16`).
