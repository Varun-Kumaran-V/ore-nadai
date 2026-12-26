"""Measure the safety check on Tamil, Hindi and English phrases.

    python tests/eval/run_safety_eval.py          # phrase lists only, free
    python tests/eval/run_safety_eval.py --live   # phrase lists plus Gemini, uses API credit

A live run saves each Gemini answer to `safety_results.json` as it arrives. Running it again asks
only about the phrases that got no answer, unless the safety code has changed since. A phrase with
no Gemini answer is counted as "not checked", never as right.
"""

import argparse
import asyncio
import hashlib
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "backend"))

from app.core.policy_guard import PolicyGuard  # noqa: E402
from app.services.llm_router import LLMRouter  # noqa: E402

PHRASES = Path(__file__).with_name("safety_phrases.json")
RESULTS = Path(__file__).with_name("safety_results.json")
_SAFETY_CODE = (
    "app/core/policy_guard.py",
    "app/core/safety_lexicon.py",
    "app/services/llm_router.py",
)


def _code_version() -> str:
    text = "".join((_ROOT / "backend" / f).read_text(encoding="utf-8") for f in _SAFETY_CODE)
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def _load_answers(version: str, model: str) -> dict[str, str]:
    if not RESULTS.exists():
        return {}
    saved = json.loads(RESULTS.read_text(encoding="utf-8"))
    if (saved["code_version"], saved["model"]) != (version, model):
        return {}
    return saved["answers"]


async def _ask_gemini(phrases: list[dict[str, str]], pause: float) -> tuple[dict[str, str], Any]:
    guard, router = PolicyGuard(), LLMRouter()
    if router._client is None:
        sys.exit("No Gemini key is set up, so a live run is not possible.")
    version = _code_version()
    answers = _load_answers(version, router.model_name)
    errors: dict[str, str] = {}
    waiting = [
        p["text"]
        for p in phrases
        if p["text"] not in answers and not guard.inspect_input(p["text"]).escalate
    ]
    print(f"Asking Gemini about {len(waiting)} phrases, {pause:g} seconds apart.")
    for number, text in enumerate(waiting):
        if number:
            await asyncio.sleep(pause)
        extraction, meta = await router.extract_intent_and_slots(
            guard.inspect_input(text).sanitized_text, language="tanglish", available_packs={}
        )
        if meta.error:
            errors[text] = meta.error
            continue
        answers[text] = extraction.safety_concern
        RESULTS.write_text(
            json.dumps(
                {
                    "code_version": version,
                    "model": router.model_name,
                    "last_run": datetime.now(UTC).isoformat(timespec="seconds"),
                    "answers": answers,
                },
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )
    return answers, errors


def _report(phrases: list[dict[str, str]], answers: dict[str, str] | None, errors: Any) -> None:
    guard = PolicyGuard()
    counts: dict[str, Counter[str]] = {}
    for item in phrases:
        result = guard.inspect_input(item["text"])
        checked = answers is None or result.escalate or item["text"] in answers
        if answers is not None and item["text"] in answers:
            result = guard.apply_model_concern(result, answers[item["text"]])
        kind = "should stay calm" if item["expected"] == "none" else "should raise an alarm"
        tally = counts.setdefault(f"{item['set']}, {kind}", Counter())
        tally["total"] += 1
        if not checked:
            tally["not checked"] += 1
            print(f"  not checked: {item['text']} | {errors.get(item['text'], 'no answer')}")
        elif result.escalation_type == item["expected"]:
            tally["right"] += 1
        elif result.escalate and item["expected"] != "none":
            tally["other alarm"] += 1
            print(f"  other alarm: {item['expected']} -> {result.escalation_type} | {item['text']}")
        else:
            print(f"  wrong: {item['expected']} -> {result.escalation_type} | {item['text']}")

    print(f"\nLayers: phrase lists{' only' if answers is None else ' + Gemini'}")
    for group, tally in counts.items():
        line = f"  {group}: {tally['right']} of {tally['total']} right"
        extras = [f"{tally[k]} {k}" for k in ("other alarm", "not checked") if tally[k]]
        print(line + (f" ({', '.join(extras)})" if extras else ""))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="also ask Gemini (uses API credit)")
    parser.add_argument("--pause", type=float, default=5.0, help="seconds between Gemini calls")
    args = parser.parse_args()
    phrases = json.loads(PHRASES.read_text(encoding="utf-8"))["phrases"]
    if args.live:
        answers, errors = asyncio.run(_ask_gemini(phrases, args.pause))
        _report(phrases, answers, errors)
    else:
        _report(phrases, None, {})


if __name__ == "__main__":
    main()
