# Unit Economics & Cost Model

> **Reference Constants (`backend/app/config.py`):** `1 USD = ₹84.00`, Sarvam `Saaras v4` = `₹0.50/min`, Sarvam `Bulbul v4 Flash` = `₹0.30/1k chars`, `gemini-3.5-flash-lite` = `USD 0.30/1M in` + `USD 2.50/1M out`.

## 1. Measured Evaluation Session Telemetry

Measured across **22 evaluated sessions** (3.77 avg turns/session, `live_api=True` / `16` live LLM sessions):

| Telemetry Dimension | Two-Loop FSM System | Raw Gemini Baseline |
| --- | --- | --- |
| **Avg Input / Output Tokens per Session** | 1376.6 in / 426.2 out | 937.5 in / 260.6 out |
| **Avg TTS Characters & Cache Hit Rate** | 456.7 chars (24.1% cached) | — |
| **Avg Live STT Audio per Session** | 1.01 sec | — |
| **Measured Avg Cost per Session** | **₹0.2411** (USD 0.002870) | ₹0.0784 (USD 0.000933) |

## 2. Projected 6-Turn Voice Call Breakdown (Calibrated from Live Token Rates)

Assumes 12s citizen audio/turn (`1.20 min` total STT), measured average `407.5` input + `123.8` output `gemini-3.5-flash-lite` tokens/turn, `118.5` TTS chars/turn with `24.1%` static prompt disk-cache hit rate:

| Component | Usage (6-Turn Call) | Cost (INR) | Cost (USD) |
| --- | --- | --- | --- |
| **Sarvam `Saaras v4` STT** | 1.20 min audio | ₹0.6000 | USD 0.007143 |
| **`gemini-3.5-flash-lite` NLU + NLG** | 2445 in / 743 out tokens | ₹0.2176 | USD 0.002590 |
| **Deterministic Python FSM + Rules** | Local CPU (`< 5 ms`) | ₹0.0000 | USD 0.000000 |
| **Sarvam `Bulbul v4 Flash` TTS (cached)** | 711 chars (24.1% cached) | ₹0.1619 | USD 0.001927 |
| **Total per 6-Turn Voice Call** | **Target `<= ₹3.00`** | **₹0.9795** | **USD 0.011661** |

## 3. Scale Projections (1,000 and 1,000,000 Citizen Journeys)

| Scale | Estimated Cost (INR) | Estimated Cost (USD) | Budget Headroom vs ₹3.00 Cap |
| --- | --- | --- | --- |
| **1,000 Citizen Journeys** | ₹979.50 | USD 11.66 | 67.3% under budget |
| **1,000,000 Citizen Journeys** | ₹979,500.00 | USD 11,661.00 | 67.3% under budget |

## 4. Cost Optimization Levers

1. **Zero-LLM Eligibility Math:** Deterministic `rule_engine.py` and `doc_graph.py` execute in `< 5 ms` with zero token spend.
2. **Static Prompt Audio Cache (`backend/cache/tts/`):** Repeated greetings, confirmations, and safety disclaimers serve directly from disk at `₹0.00` TTS cost.
3. **Offline Loop 2 Amortization:** `gemini-3.8-flash` compilation runs once per scheme (not per citizen call), amortizing compilation cost across millions of Loop 1 sessions.
