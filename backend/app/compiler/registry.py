"""Service Pack registry managing QUEUED -> COMPILING -> STAGING -> LIVE lifecycle."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.models.service_pack import PackStatus, ServicePack


class ServicePackRegistry:
    """Enforces strict Loop 1 isolation: only `live/` packs are served to citizens."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or get_settings().service_packs_dir
        self.live_dir = self.base_dir / "live"
        self.staging_dir = self.base_dir / "staging"
        self.staging_reports_dir = self.staging_dir / "reports"
        self.queue_file = self.base_dir / "queue.json"

    @staticmethod
    def pack_filename(pack_id: str) -> str:
        """Convert a pack_id like `IN-PMK` to canonical filename `in_pmk.json`."""
        return f"{pack_id.strip().lower().replace('-', '_')}.json"

    def list_live_packs(self) -> list[ServicePack]:
        """Load and validate ONLY human-approved `LIVE` packs from `live/` (never `staging/`)."""
        if not self.live_dir.exists():
            return []
        packs: list[ServicePack] = []
        for path in sorted(self.live_dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            pack = ServicePack.model_validate(data)
            if pack.status == PackStatus.LIVE:
                packs.append(pack)
        return packs

    def get_live_pack_map(self) -> dict[str, ServicePack]:
        """Return mapping of `pack_id -> ServicePack` strictly for `LIVE` packs."""
        return {pack.pack_id: pack for pack in self.list_live_packs()}

    def list_staging_pack_ids(self) -> list[str]:
        """List pack IDs currently awaiting human approval in `staging/`."""
        return [item["pack"].pack_id for item in self.list_staging_entries()]

    def list_staging_entries(self) -> list[dict[str, Any]]:
        """Load all `STAGING` packs with their QA reports and citation proofs."""
        if not self.staging_dir.exists():
            return []
        entries: list[dict[str, Any]] = []
        for path in sorted(self.staging_dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            pack = ServicePack.model_validate(data)
            report_path = self.staging_reports_dir / f"{path.stem}.qa.json"
            qa_report: dict[str, Any] | None = None
            if report_path.exists():
                qa_report = json.loads(report_path.read_text(encoding="utf-8"))
            entries.append(
                {
                    "filename": path.name,
                    "pack": pack,
                    "qa_report": qa_report,
                }
            )
        return entries

    def save_to_staging(
        self, pack: ServicePack, qa_report: dict[str, Any]
    ) -> Path:
        """Persist a QA-verified Service Pack into `staging/` (strictly blocked from Loop 1)."""
        if not qa_report.get("passed", False):
            raise ValueError(
                f"Cannot stage pack '{pack.pack_id}': QA verification failed."
            )
        staged_pack = pack.model_copy(update={"status": PackStatus.STAGING})
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        self.staging_reports_dir.mkdir(parents=True, exist_ok=True)

        filename = self.pack_filename(staged_pack.pack_id)
        pack_path = self.staging_dir / filename
        pack_path.write_text(
            json.dumps(staged_pack.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        report_path = self.staging_reports_dir / f"{pack_path.stem}.qa.json"
        report_path.write_text(
            json.dumps(qa_report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return pack_path

    def promote_to_live(self, pack_id: str) -> ServicePack:
        """One-click human approval promoting a QA-passed pack from `staging/` to `live/`."""
        target_path: Path | None = None
        target_pack: ServicePack | None = None

        if self.staging_dir.exists():
            for path in sorted(self.staging_dir.glob("*.json")):
                pack = ServicePack.model_validate(json.loads(path.read_text(encoding="utf-8")))
                if pack.pack_id.lower() == pack_id.strip().lower() or path.stem == pack_id.strip().lower():
                    target_path = path
                    target_pack = pack
                    break

        if target_path is None or target_pack is None:
            raise FileNotFoundError(f"Staged pack '{pack_id}' not found in {self.staging_dir}")

        report_path = self.staging_reports_dir / f"{target_path.stem}.qa.json"
        if report_path.exists():
            qa_report = json.loads(report_path.read_text(encoding="utf-8"))
            if not qa_report.get("passed", False):
                raise ValueError(f"Staged pack '{pack_id}' failed QA and cannot be promoted.")

        live_pack = target_pack.model_copy(update={"status": PackStatus.LIVE})
        self.live_dir.mkdir(parents=True, exist_ok=True)
        live_path = self.live_dir / self.pack_filename(live_pack.pack_id)
        live_path.write_text(
            json.dumps(live_pack.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        target_path.unlink(missing_ok=True)
        self.update_jobs_for_pack(live_pack.pack_id, "LIVE")
        return live_pack

    def read_queue(self) -> dict[str, Any]:
        """Read the Loop 2 citizen demand queue."""
        if not self.queue_file.exists():
            return {"schema_version": "1.0", "jobs": []}
        return json.loads(self.queue_file.read_text(encoding="utf-8"))

    def _write_queue(self, queue_data: dict[str, Any]) -> None:
        self.queue_file.parent.mkdir(parents=True, exist_ok=True)
        self.queue_file.write_text(
            json.dumps(queue_data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def enqueue_demand(
        self,
        *,
        query: str,
        session_id: str,
        language: str,
        detected_topic: str = "uncompiled_scheme",
    ) -> dict[str, Any]:
        """Emit an out-of-scope citizen demand-signal job into Loop 2's queue."""
        queue_data = self.read_queue()
        jobs = queue_data.setdefault("jobs", [])
        job = {
            "job_id": f"DEMAND-{len(jobs) + 1:04d}",
            "status": "QUEUED",
            "detected_topic": detected_topic,
            "query": query,
            "session_id": session_id,
            "language": language,
            "pack_id": None,
            "created_at": datetime.now(UTC).isoformat(),
            "updated_at": datetime.now(UTC).isoformat(),
        }
        jobs.append(job)
        self._write_queue(queue_data)
        return job

    def update_job_status(
        self,
        job_id: str,
        status: str,
        *,
        pack_id: str | None = None,
        error: str | None = None,
    ) -> dict[str, Any] | None:
        """Transition a queue job across QUEUED -> COMPILING -> STAGING -> LIVE."""
        queue_data = self.read_queue()
        for job in queue_data.get("jobs", []):
            if job.get("job_id") == job_id:
                job["status"] = status
                if pack_id is not None:
                    job["pack_id"] = pack_id
                if error is not None:
                    job["error"] = error
                job["updated_at"] = datetime.now(UTC).isoformat()
                self._write_queue(queue_data)
                return job
        return None

    def update_jobs_for_pack(self, pack_id: str, status: str) -> None:
        """Update all queue jobs associated with `pack_id` to `status`."""
        queue_data = self.read_queue()
        changed = False
        for job in queue_data.get("jobs", []):
            if job.get("pack_id") == pack_id:
                job["status"] = status
                job["updated_at"] = datetime.now(UTC).isoformat()
                changed = True
        if changed:
            self._write_queue(queue_data)
