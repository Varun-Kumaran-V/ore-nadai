# How the web app talks to the server

The server is `backend/app/main.py`. The web app connects to it over one WebSocket for the call and a few HTTP routes for the Inspector page.

- HTTP: `http://localhost:8000`
- WebSocket: `ws://localhost:8000/ws/citizen/{session_id}`
- Allowed origins are in `cors_origins` in `backend/app/config.py`.

The types for everything below are in `frontend/src/types/contract.ts`.

## States

| State | What the screen shows |
| --- | --- |
| `INTAKE` | The opening question |
| `DISAMBIGUATE` | "What stopped?", when the first words were not clear |
| `SLOT_FILL` | One question of the support case |
| `CONFIRM` | The summary, with yes and no buttons |
| `COMPLETE` | The reason, the fix, the place, the papers and the letter |
| `REFERRAL` | No proven reason yet, or a request outside our facts: how to find out and whom to call |
| `TRUST_SIDEBAR` | Who we are and what we never ask for, then back to the call |
| `MULTIMODAL_FALLBACK` | Typing, after two turns that could not be heard |
| `ESCALATE` | Legal help, a bribe, false papers, or a hand-over to a person |
| `EMERGENCY_ESCALATE` | 112 and 181 first |

## From the web app

Every message has the same outer shape:

```json
{ "event_type": "text_input", "session_id": "sess-123", "payload": {} }
```

| `event_type` | `payload` |
| --- | --- |
| `audio_chunk` | `audio_base64` (WAV), `tts_enabled`. In test mode also `mock_transcript` and `mock_confidence` |
| `text_input` | `text`, `low_literacy_mode`, `tts_enabled` |
| `status_photo` | `image_base64`, `mime_type`, `tts_enabled`. The photo is read and not kept |
| `cancel_tts` or `barge_in` | Empty. Stops the spoken reply |
| `set_preferences` | `low_literacy_mode`, which slows the voice |

The language is never sent. The server works it out from each turn.

## From the server

```json
{ "event_type": "assistant_response", "session_id": "sess-123", "state": "SLOT_FILL", "payload": {} }
```

| `event_type` | `payload` |
| --- | --- |
| `session_restored` | Sent on connect: `restored`, `turn_count`, `language`, `low_literacy_mode`, `proxy_mode` |
| `transcript` | What was heard, without private numbers: `transcript`, `language`, `confidence`, `stt_ms` |
| `assistant_response` | `text`, `response_intent`, `language`, `support_case`, `boundary_violations_blocked` |
| `audio_out` | `audio_base64`, `format`, `cache_hit`, `char_count` |
| `tts_cancelled` | `cancelled` |
| `inspector_debug` | Time, cost and safety events of the turn, and `case` below |
| `error` | `error`, `details` |

### `support_case`

While questions are open it is empty or holds only `open_page`, the official page to look at. With the answer it holds the whole result:

```json
{
  "proven": true,
  "scheme": "முதியோர் பென்ஷன்",
  "reason": "...",
  "how_we_know": "...",
  "fix": ["..."],
  "where_to_go": "...",
  "take_with_you": ["..."],
  "sources": [{ "name": "...", "url": "https://..." }],
  "letter": "...",
  "notice": "..."
}
```

When nothing proves a reason, `proven` is false and `still_possible` lists each reason with the way to be sure.

### `case` in `inspector_debug`

```json
{
  "known": { "scheme": "social_pension", "person": "mother", "state": "Tamil Nadu", "last_paid": "2026-08" },
  "waiting_for": "record_number",
  "confirmed": false,
  "reason": null,
  "proof": null,
  "still_possible": ["name_mismatch", "aadhaar_not_linked"]
}
```

## Inspector routes

| Method | Path | Returns |
| --- | --- | --- |
| `GET` | `/health` | Status and settings that are safe to show |
| `GET` | `/api/admin/guide` | How many schemes, reasons, questions and sources there are, and when they were checked |
| `GET` | `/api/admin/queue` | Requests the app cannot answer yet |
| `GET` | `/api/admin/telemetry` | Total turns, times and cost |
| `GET` | `/api/admin/sessions/{session_id}/audit` | State changes and turn records of one session |
| `POST` | `/api/admin/cache/prewarm` | Makes the fixed opening sentences in advance |
