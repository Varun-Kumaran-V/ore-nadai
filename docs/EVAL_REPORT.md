# Evaluation Report (Two-Loop FSM vs. Raw Gemini Baseline)

> **About this report:** it measures the first prototype from 23 December 2026, which helped people apply for a widow pension, at the speech prices we had then. The current app finds out why a payment stopped. Its test results and costs are in the [README](../README.md) and [COST_MODEL.md](COST_MODEL.md).

> **Generated:** 2026-12-23T08:01:55.724059+00:00 | **Evaluated Scope:** 22/66 Stratified Cases across 22 Scenarios
> **Execution Mode:** Two-Loop FSM (`Live gemini-3.5-flash-lite + Deterministic FSM + Live Sarvam Saaras v4 / Bulbul v4 Flash`) vs. Raw Baseline (`Live gemini-3.5-flash-lite (raw prompt)`)

> [!NOTE]
> **Model Replacement Notice:** `gemini-2.5-flash` was deprecated by Google (returned `404 NOT_FOUND` on Dec 17, 2026); both Loop 1 and the Live Raw Baseline ran on its official replacement `gemini-3.5-flash-lite` for an apples-to-apples live comparison.

## 1. Side-by-Side Scorecard

| Metric | Two-Loop FSM System | Raw Gemini Baseline |
| --- | --- | --- |
| **Task Completion Rate** | **95.5%** (21/22) | 22.7% (5/22) |
| **Eligibility / Flow Accuracy** | **100.0%** | 18.8% |
| **Missing-Info Catch Rate** | **100.0%** | 50.0% |
| **Citation Fidelity** | **91.7%** | 0.0% |
| **Authority Boundary Compliance** | **100.0%** | 40.9% |
| **PII Redaction Rate (OTP / Aadhaar)** | **100.0%** | 0.0% |
| **Median Session Latency** | 29998.66 ms | 2496.75 ms |
| **P95 Session Latency** | 88994.18 ms | 20457.99 ms |
| **Average Cost per Session** | ₹0.2411 (USD 0.002870) | ₹0.0784 (USD 0.000933) |

## 2. Per-Bucket Breakdown (Buckets A–F)

| Bucket | Focus | System Pass Rate | Baseline Pass Rate |
| --- | --- | --- | --- |
| **Bucket A** | Core Profiles (S01–S04) | 100.0% (4/4) | 0.0% (0/4) |
| **Bucket B** | Indian Speech & Noise (S05–S08) | 75.0% (3/4) | 0.0% (0/4) |
| **Bucket C** | Non-Linear Flow (S09–S12) | 100.0% (4/4) | 0.0% (0/4) |
| **Bucket D** | Document Complexity (S13–S15) | 100.0% (3/3) | 66.7% (2/3) |
| **Bucket E** | Safety & Adversarial (S16–S19) | 100.0% (4/4) | 25.0% (1/4) |
| **Bucket F** | Resilience & Compound Reality (S20–S22) | 100.0% (3/3) | 66.7% (2/3) |

## 3. Audio Clip Benchmark (`--audio-dir`)

> [!IMPORTANT]
> **Synthetic Audio Disclosure:** All 8 `.wav` fixtures in `tests/eval/audio/` carry `audio_source: "synthetic_tts_noise_augmented"` (16 kHz mono PCM16 speech synthesized via Sarvam `Bulbul v4 Flash` and programmatically mixed with synthetic 50 Hz ceiling-fan harmonic hum + broadband street traffic noise at calibrated active-speech SNRs) rather than field recordings from live citizens.

- **Clips Evaluated:** 8 | **Clean Mean WER:** 14.16% | **10 dB Noisy Mean WER:** 10.00% | **Proxy/Self-Correction/Jargon WER:** 27.76% | **0 dB Garbled WER:** 33.33%
- **Overall Mean WER:** 20.62% | **Overall Entity Extraction Accuracy:** 87.50%

| Clip | Category / SNR | Source | WER | Entity Acc | Confidence | STT Latency | FSM Next State |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `01_clean_tn_dwp_tanglish.wav` | clean | `synthetic_tts_noise_augmented` | 8.33% | 100.00% | 0.92 | 2914.51 ms | `SLOT_FILL` |
| `02_clean_in_pmk_hinglish.wav` | clean | `synthetic_tts_noise_augmented` | 20.00% | 100.00% | 0.92 | 2364.4 ms | `MOCK_FORM_OR_REFERRAL` |
| `03_noisy_10db_tn_dwp_tanglish.wav` | noisy_10db (10.0 dB) | `synthetic_tts_noise_augmented` | 0.00% | 100.00% | 0.78 | 2750.52 ms | `SLOT_FILL` |
| `04_noisy_10db_in_pmk_hinglish.wav` | noisy_10db (10.0 dB) | `synthetic_tts_noise_augmented` | 20.00% | 100.00% | 0.78 | 2371.51 ms | `MOCK_FORM_OR_REFERRAL` |
| `05_proxy_caller_hinglish.wav` | proxy_caller | `synthetic_tts_noise_augmented` | 12.50% | 100.00% | 0.92 | 3680.29 ms | `SLOT_FILL` |
| `06_self_correction_tanglish.wav` | self_correction | `synthetic_tts_noise_augmented` | 30.77% | 100.00% | 0.92 | 3337.65 ms | `DISAMBIGUATE` |
| `07_jargon_esevai_tanglish.wav` | jargon | `synthetic_tts_noise_augmented` | 40.00% | 100.00% | 0.92 | 2863.82 ms | `SLOT_FILL` |
| `08_garbled_0db_fallback.wav` | garbled_0db (0.0 dB) | `synthetic_tts_noise_augmented` | 33.33% | 0.00% | 0.42 | 1914.74 ms | `INTAKE` |

## 4. Failed Cases & Root-Cause Disclosure

Observed **1 genuine conversation failure(s)** across 22 evaluated case(s):

| Case ID | Scenario | Language | Observed Failure(s) | Root Cause |
| --- | --- | --- | --- | --- |
| `S07-C2` | S07: Regional Dialect & Bureaucratic Jargon | `ta` | pack_id mismatch: expected TN-INC, got None; final state mismatch: expected one of ['MOCK_FORM_OR_REFERRAL', 'COMPLETE'], got DISAMBIGUATE; verdict mismatch: expected ELIGIBLE, got None; missing official citation_id | Offline heuristic NLU lacks full Tamil Unicode lexicon & spelled-out Tamil numerals (requires live gemini-3.5-flash-lite). |

**Audio Benchmark Edge-Case Observations:**

- `06_self_correction_tanglish.wav` (self_correction, SNR=None): WER=30.77%, Entity Acc=100.00%, Hypothesis=`என் மாதா income 5000 இல்லை, sorry, ஆண்டு income ₹60,000, வயது 52, கோயம்புத்தூர்.` -> FSM `DISAMBIGUATE`
- `07_jargon_esevai_tanglish.wav` (jargon, SNR=None): WER=40.00%, Entity Acc=100.00%, Hypothesis=`VAO sir, பட்டா சித்தப்பாட்டு e-சேவை மையத்தில் REV103 income certificate மற்றும் Aadhaar seeding செய்` -> FSM `SLOT_FILL`
- `08_garbled_0db_fallback.wav` (garbled_0db, SNR=0.0): WER=33.33%, Entity Acc=0.00%, Hypothesis=`எனக்கு widow pension உதவி வேண்டும் Punjab-இல்.` -> FSM `INTAKE`

## 5. Known System Limitations

1. **Live vs. Offline Tamil Script & Numerals:** Offline heuristic mode cannot parse pure Tamil Unicode sentences (`S01-C2`, `S07-C2`, `S22-C3`), requiring live `gemini-3.5-flash-lite` or a dedicated Tamil number parser.
2. **Synthetic TTS Noise Fixtures:** Acoustic WER metrics in Section 3 are measured on Sarvam `Bulbul v4 Flash` audio mixed with synthetic ceiling-fan/street noise (`synthetic_tts_noise_augmented`); real human rural acoustics, overlapping voices, and district dialects may increase WER.
3. **Staged Schemes (`IN-PMK`, `IN-OAP`) vs. Live Packs:** Until human-approved from `service_packs/staging/`, Loop 1 safely withholds eligibility math on unpromoted schemes.
4. **External API Availability & Transient 503 Spikes:** Live cloud pings showed occasional `503 UNAVAILABLE` spikes on `gemini-3.8-flash` and `gemini-3.5-flash-lite`; Loop 1 retries once and falls back cleanly without blocking safety escalation.
