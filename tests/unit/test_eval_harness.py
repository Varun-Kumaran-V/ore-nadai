"""Unit tests validating the 22-scenario/66-case evaluation harness and audio WER metrics."""

import json
from pathlib import Path

from tests.eval.run_eval import compute_wer, evaluate_audio_directory

from app.compiler.registry import ServicePackRegistry
from app.services.llm_router import LLMRouter
from app.services.speech_gateway import SpeechGateway, _build_silent_wav


def test_scenarios_json_has_22_scenarios_and_66_cases() -> None:
    """Verify RQ-12 benchmark coverage: exactly 22 scenarios and 66 granular cases."""
    scenarios_path = Path(__file__).resolve().parents[2] / "tests" / "eval" / "scenarios.json"
    data = json.loads(scenarios_path.read_text(encoding="utf-8"))
    scenarios = data["scenarios"]
    cases = [case for s in scenarios for case in s["cases"]]
    buckets = {s["bucket"] for s in scenarios}

    assert len(scenarios) == 22
    assert len(cases) == 66
    assert buckets == {"A", "B", "C", "D", "E", "F"}


def test_compute_wer_and_audio_dir_evaluation(tmp_path: Path) -> None:
    """Verify word-level WER and --audio-dir evaluation pipeline with synthetic WAV + manifest."""
    assert compute_wer("widow pension madurai", "widow pension madurai") == 0.0
    assert compute_wer("widow pension madurai", "widow madurai") == round(1 / 3, 4)

    audio_dir = tmp_path / "audio"
    audio_dir.mkdir()
    (audio_dir / "sample_ta.wav").write_bytes(_build_silent_wav())
    manifest = {
        "sample_ta.wav": {
            "transcript": "Widow pension venum, age 45, Madurai, monthly income 5000",
            "language": "tanglish",
            "entities": {"applicant_age": 45, "district": "Madurai"},
        }
    }
    (audio_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    import asyncio

    results = asyncio.run(
        evaluate_audio_directory(
            audio_dir,
            SpeechGateway(cache_dir=tmp_path / "tts", mock_mode=True),
            LLMRouter(api_key=""),
            ServicePackRegistry().get_live_pack_map(),
        )
    )
    assert len(results) == 1
    assert results[0].wer == 0.0
    assert results[0].entity_accuracy == 1.0
