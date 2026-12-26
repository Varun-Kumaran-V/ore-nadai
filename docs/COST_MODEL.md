# Cost of one call

About ₹3.70, before phone charges. This is our planning figure for a call with about 1,200 characters of spoken replies, one minute of caller speech and seven Gemini turns.

| Part | Use | Price | Cost |
| --- | --- | --- | --- |
| Voice replies, Bulbul v4 Flash | 1,200 characters | ₹2.00 per 1,000 | ₹2.40 |
| Speech to text, Saaras v4 | 1 minute | ₹0.49 per minute | ₹0.49 |
| Gemini 3.5 Flash-Lite | 7 turns | $0.30 in and $2.50 out per million tokens | about ₹0.80 |

Prices were checked on 26 December 2026, with $1 taken as ₹90:

- https://www.sarvam.ai/api-pricing
- https://ai.google.dev/pricing

Photo reading and live search cost extra.

## What the test calls cost

These are averages per call from the voice test on 26 December 2026, at the prices above and with every reply counted as new audio.

| Run | Calls | Turns | Reply characters | Gemini tokens in / out | Cost |
| --- | --- | --- | --- | --- | --- |
| First run | 14 | 5.4 | 700 | 7,780 / 1,097 | ₹1.96 |
| After fixes | 8 | 6.5 | 1,015 | 9,386 / 1,348 | ₹2.71 |
| Last check | 2 | 7.0 | 1,102 | 10,382 / 1,478 | ₹2.93 |

The caller voices were short and computer-made, so real calls will use more speech. Replies that repeat are played from a saved copy and cost nothing.
