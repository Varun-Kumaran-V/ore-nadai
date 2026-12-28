"""Keeps what callers asked for that the app cannot answer yet, so people know what to add next."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.config import get_settings


class DemandQueue:
    """A JSON file with one entry per request. Private numbers are removed before it gets here."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or get_settings().service_packs_dir / "queue.json"

    def read(self) -> dict[str, Any]:
        """Return the file, or an empty queue when there is none yet."""
        if not self.path.exists():
            return {"schema_version": "1.0", "jobs": []}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def add(self, *, query: str, topic: str, session_id: str, language: str) -> dict[str, Any]:
        """Add one request and return it."""
        queue = self.read()
        jobs = queue.setdefault("jobs", [])
        job = {
            "job_id": f"DEMAND-{len(jobs) + 1:04d}",
            "status": "QUEUED",
            "detected_topic": topic,
            "query": query,
            "session_id": session_id,
            "language": language,
            "created_at": datetime.now(UTC).isoformat(),
        }
        jobs.append(job)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(queue, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        return job
