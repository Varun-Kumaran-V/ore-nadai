# Ore Nadai (ஒரே நடை, "one trip")

When a pension or other government support stops, the family can call and say so in Tamil, Hindi, English or any mix. Ore Nadai finds the reason, then tells them how to fix it, where to go, what to say and which papers to carry.

Built by Team Sollunga.

> **What it will never do.** Ore Nadai is an unofficial helper. It never logs in to a government website, never asks for an OTP, and never submits or changes anything. The family opens the official page themselves and shares what it says. The office makes the final decision.

## One call

1. **Say it your way.** "அம்மாவுக்கு pension வரல" is enough. There is no language button. The language is detected again on every turn.
2. **Answer a few questions.** It asks which scheme, which district, the last month the money came, and for proof.
3. **Show the proof.** A photo of the status page, an SMS, an officer's words or a direct answer. A caller with a keypad phone is never sent to a web page. The app names one office, what to say there and the papers to take, and works out the fix from what the officer says.
4. **Check one summary.** Everything is read back once.
5. **Get the answer.** The reason, the fix, the office, the papers and a letter to hand over.

Pension is the main journey. The same steps also cover PF and service pensions, PM-KISAN, Magalir Urimai Thogai, ration, cooking gas subsidy and scholarships.

## How it works

```mermaid
flowchart LR
    A[Caller's voice] --> B[Sarvam Saaras v4<br/>speech to text]
    B --> C[Privacy and safety<br/>policy_guard.py]
    C --> D[Gemini 3.5 Flash-Lite<br/>picks out the facts]
    D --> E[Case manager<br/>support_talk.py]
    E --> F[Reason rules<br/>support_case.py]
    F --> G[Reply writer<br/>support_words.py]
    G --> H[Sarvam Bulbul v4 Flash<br/>text to speech]
    H --> A
    I[(Scheme facts<br/>service_packs/support)] --> F
    P[Photo of a status page] --> F
```

**A reason needs proof.** Gemini only picks out what the caller said. Plain Python rules choose the reason, and only when a record, a photo, an official message or a direct answer shows it. If nothing proves a reason, the assistant says so and explains how to find out.

| Part | Where |
| --- | --- |
| 21 reasons, each with a fix, a place, papers and sources | `backend/service_packs/support/causes.json` |
| 16 proof questions | `backend/service_packs/support/checks.json` |
| Conversation and rules | `backend/app/core/support_talk.py`, `support_case.py` |
| Replies in Tamil, Hindi and English | `backend/app/core/support_words.py` |
| Aadhaar, OTP and danger-word handling | `backend/app/core/policy_guard.py`, `safety_lexicon.py` |
| Speech | `backend/app/services/speech_gateway.py` |
| Photo reading | `backend/app/services/status_photo.py` |
| Web app | `frontend/src` |

More detail is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Practice records

The payment records in this project are made up. They are in `backend/service_packs/support/practice_records.json`, numbered 4101 to 8501. No real person's record is used, and there is no connection to any government system.

Try it: say "Amma old age pension varala, Madurai", then "August", then "4101".

## Run it

You need Python 3.11 or newer, Node.js 20 or newer, and API keys for [Sarvam](https://www.sarvam.ai) and [Gemini](https://ai.google.dev).

```powershell
copy .env.example .env          # then put your two keys in .env
python -m venv .venv
.\.venv\Scripts\pip install -r backend\requirements.txt
.\scripts\dev.ps1               # starts the server and the web app
```

Open http://localhost:5173.

On Linux or macOS:

```bash
cp .env.example .env
python -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --port 8000
# in a second terminal
cd frontend && npm install && npm run dev
```

## Check it

```bash
pytest -q tests                                                   # 674 checks, no keys needed
ruff check --config backend/pyproject.toml backend tests
cd frontend && npm run lint && npm run build
npx tsx --test src/utils/audio.test.ts
```

## Voice test, 26 December 2026

We ran 14 scripted calls through live Sarvam and Gemini. The callers were computer-made voices in Tamil, Hindi, English and mixed speech, with no background noise.

- In the first run, 7 of 14 calls gave the right answer. We fixed the causes and ran the failed calls again, and each one then gave the right answer.
- The middle reply time was 4.2 seconds and the slowest was 8.7 seconds.
- It has not been tested with real callers or in noisy places yet.

## Cost of a call

We plan for about ₹3.70 a call, before phone charges. The test calls cost ₹2 to ₹3 each. The working is in [docs/COST_MODEL.md](docs/COST_MODEL.md).

## Not finished yet

- A phone line for basic phones, and an SMS slip after the call.
- Live search for new rules is written, but needs a Gemini plan that includes Google Search.
- An older part of the code helps people apply for a widow pension. Its income limit is marked `needs_human_spot_check` because we have not found an official source for it.

## Licence

MIT. See [LICENSE](LICENSE).
