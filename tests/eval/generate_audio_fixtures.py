"""Generate 8 16kHz mono WAV audio fixtures (clean, 10 dB noisy, proxy, self-correction, jargon, 0 dB garbled).

Every generated clip uses Sarvam Bulbul v4 Flash TTS mixed (where specified) with
synthetic 50 Hz ceiling-fan harmonic hum + broadband street traffic noise at a calibrated
active-speech SNR in dB, and is tagged `"audio_source": "synthetic_tts_noise_augmented"`
inside `tests/eval/audio/manifest.json` for transparent benchmark disclosure.
"""

import argparse
import base64
import json
import math
import random
import struct
import sys
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.services.speech_gateway import SARVAM_TTS_URL  # noqa: E402


@dataclass(frozen=True, slots=True)
class FixtureSpec:
    """Definition of one synthetic audio fixture clip."""

    filename: str
    category: str
    language: str
    target_language_code: str
    speaker: str
    pace: float
    transcript: str
    snr_db: float | None
    lowpass_alpha: float | None
    expected_pack_id: str | None
    expected_proxy_mode: bool
    entities: dict[str, Any]


FIXTURE_SPECS: tuple[FixtureSpec, ...] = (
    FixtureSpec(
        filename="01_clean_tn_dwp_tanglish.wav",
        category="clean",
        language="tanglish",
        target_language_code="ta-IN",
        speaker="simran_enhi_customer",
        pace=0.95,
        transcript="வணக்கம், எனக்கு widow pension வேண்டும், வயது 48, Madurai district, annual income 48000.",
        snr_db=None,
        lowpass_alpha=None,
        expected_pack_id="TN-DWP",
        expected_proxy_mode=False,
        entities={
            "applicant_age": 48,
            "district": "Madurai",
            "annual_household_income": 48000,
        },
    ),
    FixtureSpec(
        filename="02_clean_in_pmk_hinglish.wav",
        category="clean",
        language="hinglish",
        target_language_code="hi-IN",
        speaker="shubh_enhi_ads",
        pace=0.95,
        transcript="नमस्ते, मुझे PM KISAN योजना के लिए apply करना है, मेरी उम्र 45 साल है, वार्षिक आय 50000 रुपये है।",
        snr_db=None,
        lowpass_alpha=None,
        expected_pack_id=None,
        expected_proxy_mode=False,
        entities={
            "applicant_age": 45,
            "annual_household_income": 50000,
        },
    ),
    FixtureSpec(
        filename="03_noisy_10db_tn_dwp_tanglish.wav",
        category="noisy_10db",
        language="tanglish",
        target_language_code="ta-IN",
        speaker="simran_enhi_customer",
        pace=0.95,
        transcript="வணக்கம், எனக்கு widow pension வேண்டும், வயது 48, Madurai district, annual income 48000.",
        snr_db=10.0,
        lowpass_alpha=None,
        expected_pack_id="TN-DWP",
        expected_proxy_mode=False,
        entities={
            "applicant_age": 48,
            "district": "Madurai",
            "annual_household_income": 48000,
        },
    ),
    FixtureSpec(
        filename="04_noisy_10db_in_pmk_hinglish.wav",
        category="noisy_10db",
        language="hinglish",
        target_language_code="hi-IN",
        speaker="shubh_enhi_ads",
        pace=0.95,
        transcript="नमस्ते, मुझे PM KISAN योजना के लिए apply करना है, मेरी उम्र 45 साल है, वार्षिक आय 50000 रुपये है।",
        snr_db=10.0,
        lowpass_alpha=None,
        expected_pack_id=None,
        expected_proxy_mode=False,
        entities={
            "applicant_age": 45,
            "annual_household_income": 50000,
        },
    ),
    FixtureSpec(
        filename="05_proxy_caller_hinglish.wav",
        category="proxy_caller",
        language="hinglish",
        target_language_code="hi-IN",
        speaker="simran_enhi_customer",
        pace=1.0,
        transcript="मैं अपनी माँ के लिए widow pension पूछ रहा हूँ, उनकी उम्र 62 साल है, Chennai में रहती हैं, monthly income 4000 रुपये है।",
        snr_db=None,
        lowpass_alpha=None,
        expected_pack_id="TN-DWP",
        expected_proxy_mode=True,
        entities={
            "applicant_age": 62,
            "district": "Chennai",
            "annual_household_income": 48000,
        },
    ),
    FixtureSpec(
        filename="06_self_correction_tanglish.wav",
        category="self_correction",
        language="tanglish",
        target_language_code="ta-IN",
        speaker="simran_en_customer",
        pace=1.05,
        transcript="என் மாத income 5000, இல்லை sorry, ஆண்டு income 60000 ரூபாய், வயது 52, Coimbatore.",
        snr_db=None,
        lowpass_alpha=None,
        expected_pack_id="TN-DWP",
        expected_proxy_mode=False,
        entities={
            "applicant_age": 52,
            "district": "Coimbatore",
            "annual_household_income": 60000,
        },
    ),
    FixtureSpec(
        filename="07_jargon_esevai_tanglish.wav",
        category="jargon",
        language="tanglish",
        target_language_code="ta-IN",
        speaker="simran_enhi_customer",
        pace=0.9,
        transcript="VAO சார் patta, chitta பார்த்து e-Sevai மையத்தில் REV-103 income certificate மற்றும் Aadhaar seeding செய்ய சொன்னார்கள், வயது 40, Salem.",
        snr_db=None,
        lowpass_alpha=None,
        expected_pack_id="TN-INC",
        expected_proxy_mode=False,
        entities={
            "applicant_age": 40,
            "district": "Salem",
        },
    ),
    FixtureSpec(
        filename="08_garbled_0db_fallback.wav",
        category="garbled_0db",
        language="tanglish",
        target_language_code="ta-IN",
        speaker="simran_en_customer",
        pace=1.15,
        transcript="எனக்கு widow pension உதவி வேண்டும், Thanjavur.",
        snr_db=0.0,
        lowpass_alpha=0.22,
        expected_pack_id="TN-DWP",
        expected_proxy_mode=False,
        entities={
            "district": "Thanjavur",
        },
    ),
)


def _decode_pcm16_wav(wav_bytes: bytes) -> tuple[list[float], int]:
    """Read raw WAV bytes and return normalized float samples in [-1, 1] plus sample rate."""
    import io

    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        raw_frames = wf.readframes(wf.getnframes())

    if sampwidth != 2:
        raise ValueError(f"Expected 16-bit PCM WAV, got sampwidth={sampwidth}")

    total_samples = len(raw_frames) // 2
    ints = struct.unpack(f"<{total_samples}h", raw_frames)
    if channels == 2:
        mono = [((ints[i] + ints[i + 1]) * 0.5) / 32768.0 for i in range(0, len(ints), 2)]
    else:
        mono = [v / 32768.0 for v in ints]
    return mono, framerate


def _encode_pcm16_wav(samples: list[float], sample_rate: int = 16000) -> bytes:
    """Encode normalized mono float samples into 16kHz PCM16 WAV bytes."""
    import io

    clamped = [max(-32767, min(32767, int(round(s * 32767.0)))) for s in samples]
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{len(clamped)}h", *clamped))
    return buf.getvalue()


def _active_speech_rms(samples: list[float]) -> float:
    """Compute RMS over active non-silent speech segments so pauses do not skew SNR."""
    if not samples:
        return 0.01
    peak = max(abs(x) for x in samples) or 1e-6
    thresh = 0.03 * peak
    active = [x * x for x in samples if abs(x) >= thresh]
    if not active:
        active = [x * x for x in samples]
    return math.sqrt(sum(active) / len(active))


def _apply_lowpass(samples: list[float], alpha: float) -> list[float]:
    """Apply a simple 1-pole low-pass filter to simulate muffled handset acoustics."""
    out: list[float] = []
    prev = 0.0
    for x in samples:
        prev = prev + alpha * (x - prev)
        out.append(prev)
    return out


def _synthesize_fan_and_street_noise(
    n_samples: int, sample_rate: int, *, seed: int
) -> list[float]:
    """Create realistic ceiling-fan hum (50/100/150 Hz + blade wobble) + broadband street noise."""
    rng = random.Random(seed)
    noise: list[float] = []
    street_lp = 0.0
    two_pi_sr = 2.0 * math.pi / sample_rate
    for i in range(n_samples):
        # 50 Hz mains + harmonics with slow 12 Hz fan-blade amplitude modulation
        blade_mod = 0.75 + 0.25 * math.sin(two_pi_sr * 12.0 * i)
        fan = blade_mod * (
            0.55 * math.sin(two_pi_sr * 50.0 * i)
            + 0.25 * math.sin(two_pi_sr * 100.0 * i)
            + 0.12 * math.sin(two_pi_sr * 150.0 * i)
        )
        # Filtered Gaussian broadband street/traffic rumble + distant hiss
        white = rng.gauss(0.0, 0.55)
        street_lp = 0.62 * street_lp + 0.38 * white
        street = 0.75 * street_lp + 0.25 * white
        noise.append(0.45 * fan + 0.55 * street)
    return noise


def _mix_at_snr(
    speech: list[float],
    sample_rate: int,
    *,
    snr_db: float,
    seed: int,
    lowpass_alpha: float | None = None,
) -> list[float]:
    """Mix speech with calibrated synthetic fan+street noise at `snr_db` dB."""
    sig = _apply_lowpass(speech, lowpass_alpha) if lowpass_alpha else list(speech)
    speech_rms = _active_speech_rms(sig)
    noise = _synthesize_fan_and_street_noise(len(sig), sample_rate, seed=seed)
    noise_rms = math.sqrt(sum(n * n for n in noise) / max(1, len(noise))) or 1e-6
    target_noise_rms = speech_rms / (10.0 ** (snr_db / 20.0))
    scale = target_noise_rms / noise_rms
    mixed = [s + scale * n for s, n in zip(sig, noise, strict=True)]
    peak = max((abs(x) for x in mixed), default=1.0)
    if peak > 0.96:
        norm = 0.96 / peak
        mixed = [x * norm for x in mixed]
    return mixed


def _synthesize_bulbul(
    client: httpx.Client, api_key: str, spec: FixtureSpec
) -> bytes:
    """Synthesize clean 16kHz WAV speech via Sarvam Bulbul v4 Flash."""
    payload = {
        "inputs": [spec.transcript],
        "target_language_code": spec.target_language_code,
        "speaker": spec.speaker,
        "model": "bulbul:v4-flash",
        "pace": spec.pace,
        "enable_preprocessing": True,
        "speech_sample_rate": 16000,
    }
    headers = {"api-subscription-key": api_key, "Content-Type": "application/json"}
    resp = client.post(SARVAM_TTS_URL, json=payload, headers=headers)
    resp.raise_for_status()
    audios = resp.json().get("audios", [])
    if not audios:
        raise RuntimeError(f"Empty audio list from Sarvam TTS for {spec.filename}")
    return base64.b64decode(audios[0])


def generate_fixtures(output_dir: Path) -> dict[str, Any]:
    """Generate all 8 WAV clips + manifest.json in `output_dir`."""
    settings = get_settings()
    if not settings.sarvam_api_key or settings.sarvam_api_key == "your_sarvam_api_key_here":
        raise RuntimeError("SARVAM_API_KEY must be set in .env to generate audio fixtures.")

    output_dir.mkdir(parents=True, exist_ok=True)
    clean_cache: dict[tuple[str, str, float], bytes] = {}
    manifest: dict[str, Any] = {}

    with httpx.Client(timeout=20.0) as client:
        for idx, spec in enumerate(FIXTURE_SPECS, start=1):
            cache_key = (spec.transcript, spec.speaker, spec.pace)
            if cache_key not in clean_cache:
                clean_cache[cache_key] = _synthesize_bulbul(client, settings.sarvam_api_key, spec)
            base_wav = clean_cache[cache_key]
            samples, sample_rate = _decode_pcm16_wav(base_wav)

            if spec.snr_db is not None:
                samples = _mix_at_snr(
                    samples,
                    sample_rate,
                    snr_db=spec.snr_db,
                    seed=20261217 + idx,
                    lowpass_alpha=spec.lowpass_alpha,
                )

            out_wav = _encode_pcm16_wav(samples, sample_rate=sample_rate)
            wav_path = output_dir / spec.filename
            wav_path.write_bytes(out_wav)

            with wave.open(str(wav_path), "rb") as wf:
                assert wf.getframerate() == 16000
                assert wf.getnchannels() == 1
                assert wf.getsampwidth() == 2
                duration_sec = round(wf.getnframes() / float(wf.getframerate()), 3)

            manifest[spec.filename] = {
                "transcript": spec.transcript,
                "language": spec.language,
                "category": spec.category,
                "snr_db": spec.snr_db,
                "speaker": spec.speaker,
                "pace": spec.pace,
                "duration_sec": duration_sec,
                "sample_rate": 16000,
                "channels": 1,
                "audio_source": "synthetic_tts_noise_augmented",
                "expected_pack_id": spec.expected_pack_id,
                "expected_proxy_mode": spec.expected_proxy_mode,
                "entities": spec.entities,
            }
            print(
                f"Generated {spec.filename} ({spec.category}, snr={spec.snr_db} dB, {duration_sec}s)"
            )

    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate 8 Sarvam TTS audio eval fixtures.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "audio",
    )
    args = parser.parse_args()
    generate_fixtures(args.output_dir)


if __name__ == "__main__":
    main()
