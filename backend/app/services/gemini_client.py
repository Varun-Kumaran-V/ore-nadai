"""The Gemini connection shared by web research and photo reading."""

from google import genai
from google.genai import types

from app.config import get_settings


def live_client(timeout_ms: int) -> genai.Client | None:
    """Return a client, or None in tests and when no key is set, so calls still work offline."""
    settings = get_settings()
    key = settings.gemini_api_key
    if not key or key == "your_gemini_api_key_here" or settings.app_env == "test":
        return None
    return genai.Client(api_key=key, http_options=types.HttpOptions(timeout=timeout_ms))
