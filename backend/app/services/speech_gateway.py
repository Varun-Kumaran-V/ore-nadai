"""Sarvam AI Saaras v4 STT + Bulbul v4 Flash TTS + static audio cache (RQ-02, RQ-10, RQ-11)."""

import asyncio
import base64
import contextlib
import hashlib
import json
import math
import re
import struct
import time
import wave
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx
import websockets

from app.config import get_settings
from app.core.language import reply_language

SARVAM_STT_WS_URL = "wss://api.sarvam.ai/speech-to-text/ws"
SARVAM_STT_REST_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"
DEFAULT_BULBUL_V4_SPEAKER = "simran_enhi_customer"
_SERVED_LANGUAGES = ("ta-IN", "hi-IN", "en-IN")
# Bulbul refuses a longer piece of text, so a long reply is spoken in parts.
TTS_MAX_CHARS = 450
# A one-word answer goes in one request, because the streaming route sends nothing back for it.
SHORT_AUDIO_SECONDS = 2.5


def _speech_parts(text: str) -> list[str]:
    """Split `text` at sentence ends into parts that Bulbul accepts."""
    parts: list[str] = []
    for sentence in re.split(r"(?<=[.!?।])\s+", text.strip()):
        while len(sentence) > TTS_MAX_CHARS:
            cut = sentence.rfind(" ", 0, TTS_MAX_CHARS)
            cut = cut if cut > 0 else TTS_MAX_CHARS
            parts.append(sentence[:cut])
            sentence = sentence[cut:].strip()
        if parts and len(parts[-1]) + 1 + len(sentence) <= TTS_MAX_CHARS:
            parts[-1] = f"{parts[-1]} {sentence}"
        elif sentence:
            parts.append(sentence)
    return parts


def _join_wavs(clips: list[bytes]) -> bytes:
    """Join WAV clips of the same format into one."""
    if len(clips) == 1:
        return clips[0]
    joined = BytesIO()
    with wave.open(joined, "wb") as out:
        for index, clip in enumerate(clips):
            with wave.open(BytesIO(clip), "rb") as part:
                if index == 0:
                    out.setparams(part.getparams())
                out.writeframes(part.readframes(part.getnframes()))
    return joined.getvalue()


def _sarvam_code(language: str) -> str:
    """Return Sarvam's code for one of our language codes, such as 'ta-IN' for 'tanglish'."""
    return f"{reply_language(language)}-IN"


def _build_silent_wav(duration_ms: int = 120, sample_rate: int = 16000) -> bytes:
    """Create a valid minimal PCM16 WAV header + silent frames for mock/offline testing."""
    num_samples = max(1, int(sample_rate * duration_ms / 1000))
    data_size = num_samples * 2
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,
        1,
        1,
        sample_rate,
        sample_rate * 2,
        2,
        16,
        b"data",
        data_size,
    )
    return header + (b"\x00\x00" * num_samples)


def _estimate_pcm16_snr_db(wav_bytes: bytes) -> float | None:
    """Estimate active-to-floor SNR (dB) on PCM16 WAV audio for noise-aware confidence."""
    if len(wav_bytes) < 2000 or not wav_bytes.startswith(b"RIFF"):
        return None
    try:
        with wave.open(BytesIO(wav_bytes), "rb") as wf:
            if wf.getsampwidth() != 2 or wf.getframerate() < 8000:
                return None
            raw = wf.readframes(wf.getnframes())
    except Exception:
        return None

    total = len(raw) // 2
    if total < 960:
        return None
    samples = struct.unpack(f"<{total}h", raw)
    win = 480
    rms_list = sorted(
        math.sqrt(sum(x * x for x in samples[i : i + win]) / win)
        for i in range(0, len(samples) - win, win)
    )
    if not rms_list:
        return None
    floor_rms = rms_list[max(0, int(0.15 * len(rms_list)))] or 1.0
    speech_rms = rms_list[min(len(rms_list) - 1, int(0.90 * len(rms_list)))]
    signal_amp = math.sqrt(max(1.0, speech_rms * speech_rms - floor_rms * floor_rms))
    return round(20.0 * math.log10(signal_amp / floor_rms), 2)


@dataclass(slots=True)
class STTResult:
    """Speech-to-text transcription output with confidence and timing."""

    transcript: str
    language: str
    confidence: float = 1.0
    audio_duration_sec: float = 0.0
    stt_ms: float = 0.0


@dataclass(slots=True)
class TTSResult:
    """Text-to-speech synthesis output with cache and cost metadata."""

    audio_bytes: bytes
    language: str
    char_count: int
    cache_hit: bool = False
    cancelled: bool = False
    tts_ms: float = 0.0


class SpeechGateway:
    """Streaming Sarvam Saaras v4 STT + Bulbul v4 Flash TTS with local disk cache."""

    ELDERLY_PAUSE_ENDPOINT_MS = 1600  # 1.4s-1.8s pause tolerance (RQ-02)

    def __init__(
        self,
        cache_dir: Path | None = None,
        mock_mode: bool | None = None,
        api_key: str | None = None,
    ) -> None:
        settings = get_settings()
        self.cache_dir = cache_dir or settings.tts_cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.default_speaker = settings.sarvam_tts_speaker or DEFAULT_BULBUL_V4_SPEAKER
        self.api_key = settings.sarvam_api_key if api_key is None else api_key
        if mock_mode is not None:
            self.mock_mode = mock_mode
        else:
            # Automatically operate safely in mock mode when explicitly enabled or key is placeholder.
            self.mock_mode = settings.mock_speech_mode or not self._has_live_key(self.api_key)
        self._cancel_events: dict[str, asyncio.Event] = {}

    @staticmethod
    def _has_live_key(key: str) -> bool:
        return bool(key) and key != "your_sarvam_api_key_here"

    def get_cancel_event(self, session_id: str) -> asyncio.Event:
        """Return or create an active TTS cancellation event for a session."""
        event = self._cancel_events.get(session_id)
        if event is None or event.is_set():
            event = asyncio.Event()
            self._cancel_events[session_id] = event
        return event

    def cancel_tts(self, session_id: str) -> bool:
        """Signal immediate TTS cancellation for barge-in (<= 300ms, RQ-10)."""
        event = self._cancel_events.get(session_id)
        if event is None:
            event = asyncio.Event()
            self._cancel_events[session_id] = event
        was_active = not event.is_set()
        event.set()
        return was_active

    def _cache_path(
        self, text: str, language: str, speaker: str, pace: float = 1.0
    ) -> Path:
        digest = hashlib.sha256(
            f"{language}|{speaker}|{pace:.2f}|{text.strip()}".encode()
        ).hexdigest()
        return self.cache_dir / f"{digest}.wav"

    async def _transcribe_rest_fallback(
        self,
        audio_bytes: bytes,
        *,
        lang_code: str,
        prompt: str,
    ) -> tuple[str, str]:
        """Fallback to Sarvam Saaras v4 REST STT when WS yields no transcript frame."""
        headers = {"api-subscription-key": self.api_key}
        data: dict[str, str] = {
            "model": "saaras:v4",
            "mode": "codemix",
            "language_code": lang_code,
        }
        if prompt:
            data["prompt"] = prompt
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                SARVAM_STT_REST_URL,
                headers=headers,
                data=data,
                files={"file": ("citizen.wav", audio_bytes, "audio/wav")},
            )
            resp.raise_for_status()
            body = resp.json()
        return str(body.get("transcript", "")), str(body.get("language_code", lang_code))

    async def _transcribe_stream(
        self, audio_bytes: bytes, *, lang_code: str, prompt: str
    ) -> tuple[str, str, float]:
        """Transcribe over the streaming route. Return (transcript, language, confidence)."""
        headers = {"Api-Subscription-Key": self.api_key}
        ws_url = (
            f"{SARVAM_STT_WS_URL}?model=saaras:v4&mode=codemix"
            f"&language-code={lang_code}&flush_signal=true&vad_signals=true"
        )
        config_frame: dict[str, Any] = {
            "type": "config",
            "prompt": prompt,
            "vad_silence_duration_ms": self.ELDERLY_PAUSE_ENDPOINT_MS,
        }
        audio_chunks = [
            audio_bytes[i : i + 64000] for i in range(0, len(audio_bytes), 64000)
        ] or [b""]

        transcript_parts: list[str] = []
        detected_lang = lang_code
        confidence = 0.92
        try:
            async with websockets.connect(
                ws_url, additional_headers=headers, open_timeout=8
            ) as ws:
                await ws.send(json.dumps(config_frame))
                for chunk in audio_chunks:
                    if not chunk:
                        continue
                    await ws.send(
                        json.dumps(
                            {
                                "audio": {
                                    "data": base64.b64encode(chunk).decode("ascii"),
                                    "sample_rate": 16000,
                                    "encoding": "audio/wav",
                                }
                            }
                        )
                    )
                await ws.send(json.dumps({"type": "flush"}))

                saw_data = False
                for _ in range(16):
                    frame_timeout = 0.35 if saw_data else 6.0
                    raw_reply = await asyncio.wait_for(ws.recv(), timeout=frame_timeout)
                    parsed = json.loads(raw_reply)
                    msg_type = parsed.get("type")
                    if msg_type == "events":
                        continue
                    if msg_type == "data":
                        payload = parsed.get("data", {})
                        piece = str(payload.get("transcript", "")).strip()
                        if piece:
                            transcript_parts.append(piece)
                        detected_lang = str(payload.get("language_code", lang_code))
                        if payload.get("language_probability") is not None:
                            confidence = float(payload["language_probability"])
                        saw_data = True
                        continue
                    if msg_type == "error":
                        break
        except (TimeoutError, websockets.exceptions.ConnectionClosedOK):
            pass
        except Exception:
            transcript_parts = []

        return " ".join(transcript_parts).strip(), detected_lang, confidence

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language: str = "tanglish",
        hotwords: list[str] | None = None,
        mock_transcript: str | None = None,
        mock_confidence: float = 0.95,
    ) -> STTResult:
        """Transcribe citizen audio via Sarvam Saaras v4 (`codemix` + hotwords) or mock mode."""
        t0 = time.perf_counter()
        est_duration = max(0.5, len(audio_bytes) / 32000.0) if audio_bytes else 1.5

        if self.mock_mode:
            transcript = mock_transcript if mock_transcript is not None else ""
            if not transcript and audio_bytes:
                try:
                    decoded = audio_bytes.decode("utf-8", errors="ignore").strip()
                    if decoded.isprintable() and len(decoded) > 2:
                        transcript = decoded
                except Exception:
                    transcript = ""
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return STTResult(
                transcript=transcript,
                language=language,
                confidence=mock_confidence,
                audio_duration_sec=est_duration,
                stt_ms=round(elapsed_ms, 2),
            )

        # Sarvam works out the language of each turn, so a caller can switch at any time.
        lang_code = "unknown"
        prompt_terms = ", ".join((hotwords or [])[:50])
        transcript, detected_lang, confidence = "", lang_code, 0.92
        if est_duration <= SHORT_AUDIO_SECONDS:
            # If this fails, the streaming route below gets its turn.
            with contextlib.suppress(Exception):
                transcript, detected_lang = await self._transcribe_rest_fallback(
                    audio_bytes, lang_code=lang_code, prompt=prompt_terms
                )
        if not transcript:
            transcript, detected_lang, confidence = await self._transcribe_stream(
                audio_bytes, lang_code=lang_code, prompt=prompt_terms
            )
        used_acoustic_conf = False
        if not transcript and audio_bytes:
            try:
                transcript, detected_lang = await self._transcribe_rest_fallback(
                    audio_bytes, lang_code=lang_code, prompt=prompt_terms
                )
            except Exception:
                transcript = ""
        else:
            used_acoustic_conf = confidence == 0.92

        # A very short reply can be heard as a language we do not serve. Ask once more in the
        # language the call is already in.
        if transcript and audio_bytes and detected_lang not in (*_SERVED_LANGUAGES, "unknown"):
            # If this fails, the first transcript is still the best one we have.
            with contextlib.suppress(Exception):
                transcript, detected_lang = await self._transcribe_rest_fallback(
                    audio_bytes, lang_code=_sarvam_code(language), prompt=prompt_terms
                )

        if transcript and (used_acoustic_conf or confidence == 0.92):
            snr_db = _estimate_pcm16_snr_db(audio_bytes)
            if snr_db is not None:
                if snr_db < 4.5:
                    confidence = 0.42
                elif snr_db < 14.0:
                    confidence = 0.78

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return STTResult(
            transcript=transcript,
            language=detected_lang,
            confidence=confidence if transcript else 0.0,
            audio_duration_sec=est_duration,
            stt_ms=round(elapsed_ms, 2),
        )

    async def _speak(self, text: str, language: str, speaker: str, pace: float) -> bytes:
        """Turn one short piece of text into a WAV clip. Return b"" if Sarvam does not answer."""
        payload = {
            "inputs": [text],
            "target_language_code": _sarvam_code(language),
            "speaker": speaker,
            "model": "bulbul:v4-flash",
            "pace": pace,
            "enable_preprocessing": True,
            "speech_sample_rate": 16000,
        }
        headers = {"api-subscription-key": self.api_key, "Content-Type": "application/json"}
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(12.0, connect=6.0, read=10.0)
        ) as client:
            for attempt in range(3):
                try:
                    resp = await client.post(SARVAM_TTS_URL, json=payload, headers=headers)
                    resp.raise_for_status()
                    audios = resp.json().get("audios") or [""]
                    return base64.b64decode(audios[0])
                except (httpx.HTTPError, ValueError):
                    if attempt < 2:
                        await asyncio.sleep(0.3 * (attempt + 1))
        return b""

    async def synthesize(
        self,
        text: str,
        *,
        language: str = "tanglish",
        speaker: str | None = None,
        low_literacy_mode: bool = False,
        session_id: str | None = None,
        use_cache: bool = True,
    ) -> TTSResult:
        """Synthesize speech via Bulbul v4 Flash with local disk caching and barge-in cancel."""
        t0 = time.perf_counter()
        active_speaker = speaker or self.default_speaker
        pace = 0.85 if low_literacy_mode else 1.0

        cancel_event = self.get_cancel_event(session_id) if session_id else None
        if cancel_event and cancel_event.is_set():
            return TTSResult(
                audio_bytes=b"",
                language=language,
                char_count=len(text),
                cancelled=True,
                tts_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )

        cache_file = self._cache_path(text, language, active_speaker, pace)
        if use_cache and cache_file.exists():
            cached = cache_file.read_bytes()
            return TTSResult(
                audio_bytes=cached,
                language=language,
                char_count=len(text),
                cache_hit=True,
                tts_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )

        if self.mock_mode:
            audio = _build_silent_wav()
            if use_cache and text.strip():
                cache_file.write_bytes(audio)
            return TTSResult(
                audio_bytes=audio,
                language=language,
                char_count=len(text),
                cache_hit=False,
                tts_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )

        clips = await asyncio.gather(
            *(self._speak(part, language, active_speaker, pace) for part in _speech_parts(text))
        )
        if not clips or not all(clips):
            return TTSResult(
                audio_bytes=_build_silent_wav(),
                language=language,
                char_count=len(text),
                cache_hit=False,
                tts_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )

        if cancel_event and cancel_event.is_set():
            return TTSResult(
                audio_bytes=b"",
                language=language,
                char_count=len(text),
                cancelled=True,
                tts_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )

        audio_bytes = _join_wavs(clips)
        if use_cache:
            cache_file.write_bytes(audio_bytes)

        return TTSResult(
            audio_bytes=audio_bytes,
            language=language,
            char_count=len(text),
            cache_hit=False,
            tts_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )

    async def prewarm_static_prompts(
        self, prompts: list[tuple[str, str]]
    ) -> int:
        """Pre-warm static Tamil/Hindi/Tanglish/Hinglish prompts into disk cache."""
        warmed = 0
        for text, language in prompts:
            res = await self.synthesize(text, language=language, use_cache=True)
            if res.audio_bytes:
                warmed += 1
        return warmed
