"""Global pytest fixtures isolating unit tests from live API keys and `.env` network calls."""

import os
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

_ROOT_DIR = str(Path(__file__).resolve().parents[1])
_BACKEND_DIR = str(Path(__file__).resolve().parents[1] / "backend")
for _path in (_ROOT_DIR, _BACKEND_DIR):
    if _path not in sys.path:
        sys.path.insert(0, _path)

# Force test-mode environment before `app.main` or services are imported.
os.environ["APP_ENV"] = "test"
os.environ["MOCK_SPEECH_MODE"] = "true"
os.environ["GEMINI_API_KEY"] = ""
os.environ["SARVAM_API_KEY"] = ""

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _isolate_test_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Ensure every unit test runs deterministically without outbound network APIs."""
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("MOCK_SPEECH_MODE", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("SARVAM_API_KEY", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
