# Architecture

Ore Nadai has one job: find out why a family's government support stopped, prove it, and send them to the right place once.

## One turn of a call

```mermaid
sequenceDiagram
    participant C as Web app
    participant W as Server (ws_citizen.py)
    participant S as Sarvam Saaras v4
    participant P as Policy guard
    participant G as Gemini 3.5 Flash-Lite
    participant R as Case and reason rules
    participant T as Sarvam Bulbul v4 Flash

    C->>W: Voice, text or a photo
    W->>S: Audio, mixed-language mode
    S-->>W: Transcript and confidence
    W->>P: Remove Aadhaar and OTP, look for danger words
    alt The caller sounds in danger
        P-->>C: 112 or 14416 first
    else Safe
        W->>G: What did the caller say?
        G-->>W: Scheme, month, place and answers as JSON
        W->>R: Facts and proof so far
        R-->>W: Next question, summary, or reason and fix
        W->>T: Reply in the caller's language
        T-->>C: Spoken reply and result card
    end
```

## The support case

```mermaid
stateDiagram-v2
    [*] --> Scheme : "My money stopped"
    Scheme --> Details : Which scheme, district and month
    Details --> Proof : Number, photo, SMS or a direct answer
    Proof --> Proof : One proof question at a time
    Proof --> Summary : Enough is known
    Summary --> Details : The caller corrects something
    Summary --> Answer : The caller says yes
    Answer --> [*]
```

- `support_talk.py` runs the conversation. It asks one question at a time and reads everything back once.
- `support_case.py` holds the reason rules. A reason counts only when a record, a photo, an official message or a direct answer shows it. Gemini and news never choose the reason.
- `support_cues.py` recognises everyday phrases when Gemini is not available.
- `support_words.py` holds the reply sentences in three languages, so facts do not change in translation.
- `support_guide.py` loads the facts in `service_packs/support/`.

## Limits built in

- There is no connection to a government system. Official status pages ask for a captcha or an OTP, so the family opens them and shares the result.
- Payment records are made up and carry a "Practice record" label on screen.
- Aadhaar and OTP digits are removed before anything is saved.
- After two unclear answers the call moves to typing or to a person.
- The reply always leaves the final decision to the office.

## New schemes and rule changes

Every reason, fix, office, paper and source is in the JSON files in `backend/service_packs/support/`. Changing a rule means editing those files, and `support_guide.py` refuses to load them if a source or a cause is missing.

A request the app has no facts for, such as applying for a new scheme, gets the helpline instead of a guess. `demand_queue.py` keeps it, without private numbers, so people can see which scheme to add next.

Planned: search official pages for changes, check each citation, and hold every change until a person approves it.

## Records

`telemetry.py` saves the time, cost and state of each turn in SQLite. The Inspector page in the web app shows them for the current call, with the facts heard so far and the proof behind the reason.
