"""Environment settings and pricing constants for Loop 1 and Loop 2."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application runtime settings loaded from environment variables or `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development", alias="APP_ENV")
    sarvam_api_key: str = Field(default="", alias="SARVAM_API_KEY")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    telemetry_db_path: str = Field(default="backend/telemetry.db", alias="TELEMETRY_DB_PATH")
    default_currency: str = Field(default="INR", alias="DEFAULT_CURRENCY")
    mock_speech_mode: bool = Field(default=False, alias="MOCK_SPEECH_MODE")

    # Explicit current-generation models (Gemini 2.5 Flash/Pro deprecated Dec 2026)
    gemini_loop1_model: str = "gemini-3.5-flash-lite"
    gemini_loop2_model: str = "gemini-3.8-flash"
    sarvam_tts_speaker: str = "simran_enhi_customer"

    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "*",
            "http://localhost:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "https://aistudio.google.com",
        ]
    )

    # Path defaults relative to backend/
    service_packs_dir: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parents[1] / "service_packs"
    )
    tts_cache_dir: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parents[1] / "cache" / "tts"
    )

    # Prices from https://www.sarvam.ai/api-pricing and https://ai.google.dev/pricing (26 Dec 2026)
    usd_to_inr: float = 90.0
    sarvam_stt_inr_per_min: float = 0.49
    sarvam_tts_inr_per_1k_chars: float = 2.00
    gemini_flash_input_usd_per_1m: float = 0.30
    gemini_flash_output_usd_per_1m: float = 2.50
    gemini_pro_input_usd_per_1m: float = 0.75
    gemini_pro_output_usd_per_1m: float = 3.75


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
