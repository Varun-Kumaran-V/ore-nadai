"""Long replies are spoken in parts, and one-word answers skip the slow route."""

import asyncio
import wave
from io import BytesIO
from pathlib import Path

import pytest

from app.services.speech_gateway import (
    TTS_MAX_CHARS,
    SpeechGateway,
    _build_silent_wav,
    _speech_parts,
)

LONG = "ஆதார் லிங்க் ஆகல. பேங்க்ல போய் லிங்க் பண்ணுங்க! எல்லாம் சரியா? " * 20


def test_parts_fit_and_nothing_is_lost() -> None:
    for text in (LONG, "word " * 300, "यह ठीक है। " * 90):
        parts = _speech_parts(text)
        assert all(0 < len(part) <= TTS_MAX_CHARS for part in parts)
        assert " ".join(parts).split() == text.split()


def test_a_long_reply_becomes_one_clip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    gateway = SpeechGateway(cache_dir=tmp_path, mock_mode=False, api_key="k")
    spoken: list[str] = []

    async def speak(text: str, *_: object) -> bytes:
        spoken.append(text)
        return _build_silent_wav(1000)

    monkeypatch.setattr(gateway, "_speak", speak)
    result = asyncio.run(gateway.synthesize(LONG))
    with wave.open(BytesIO(result.audio_bytes)) as clip:
        assert clip.getnframes() == 16000 * len(spoken)
    assert len(spoken) > 1
    assert asyncio.run(gateway.synthesize(LONG)).cache_hit


def test_a_short_answer_skips_the_streaming_route(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gateway = SpeechGateway(cache_dir=tmp_path, mock_mode=False, api_key="k")
    used: list[str] = []

    async def rest(*_: object, **__: object) -> tuple[str, str]:
        used.append("rest")
        return "ஆமா", "ta-IN"

    async def stream(*_: object, **__: object) -> tuple[str, str, float]:
        used.append("stream")
        return "அம்மாவுக்கு பென்ஷன் வரல", "ta-IN", 0.9

    monkeypatch.setattr(gateway, "_transcribe_rest_fallback", rest)
    monkeypatch.setattr(gateway, "_transcribe_stream", stream)
    assert asyncio.run(gateway.transcribe(_build_silent_wav(900))).transcript == "ஆமா"
    asyncio.run(gateway.transcribe(_build_silent_wav(4000)))
    assert used == ["rest", "stream"]
