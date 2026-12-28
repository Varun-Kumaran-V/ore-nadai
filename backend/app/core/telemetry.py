"""Saves the time and cost of every turn, and the session itself, in SQLite."""

import json
import sqlite3
import statistics
import threading
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.config import Settings, get_settings
from app.models.session import CitizenSession


@dataclass(slots=True)
class TurnTelemetry:
    """Latency and itemized cost record for a single citizen turn."""

    session_id: str
    turn_index: int
    stt_ms: float = 0.0
    llm_ms: float = 0.0
    fsm_ms: float = 0.0
    tts_ms: float = 0.0
    total_ms: float = 0.0
    stt_audio_sec: float = 0.0
    llm_input_tokens: int = 0
    llm_output_tokens: int = 0
    tts_chars: int = 0
    cost_inr: float = 0.0
    cost_usd: float = 0.0
    cache_hit: bool = False
    fsm_state: str = "INTAKE"
    timestamp: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


def calculate_turn_cost(
    *,
    stt_audio_sec: float = 0.0,
    llm_input_tokens: int = 0,
    llm_output_tokens: int = 0,
    tts_chars: int = 0,
    cache_hit: bool = False,
    settings: Settings | None = None,
) -> tuple[float, float]:
    """Compute exact itemized `(cost_inr, cost_usd)` from usage metrics."""
    cfg = settings or get_settings()
    stt_inr = (stt_audio_sec / 60.0) * cfg.sarvam_stt_inr_per_min
    tts_inr = 0.0 if cache_hit else (tts_chars / 1000.0) * cfg.sarvam_tts_inr_per_1k_chars
    llm_usd = (
        (llm_input_tokens / 1_000_000.0) * cfg.gemini_flash_input_usd_per_1m
        + (llm_output_tokens / 1_000_000.0) * cfg.gemini_flash_output_usd_per_1m
    )
    llm_inr = llm_usd * cfg.usd_to_inr
    total_inr = stt_inr + tts_inr + llm_inr
    total_usd = total_inr / cfg.usd_to_inr if cfg.usd_to_inr else 0.0
    return round(total_inr, 6), round(total_usd, 6)


class TelemetryLedger:
    """SQLite-backed turn telemetry and persistent session snapshot store."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        settings = get_settings()
        self.db_path = str(db_path if db_path is not None else settings.telemetry_db_path)
        self._lock = threading.Lock()
        self._memory_conn: sqlite3.Connection | None = None
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        else:
            self._memory_conn = sqlite3.connect(":memory:", check_same_thread=False)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        if self._memory_conn is not None:
            return self._memory_conn
        return sqlite3.connect(self.db_path, check_same_thread=False)

    def _close_if_needed(self, conn: sqlite3.Connection) -> None:
        if self._memory_conn is None:
            conn.close()

    def _init_schema(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS turn_telemetry (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT NOT NULL,
                        turn_index INTEGER NOT NULL,
                        stt_ms REAL NOT NULL,
                        llm_ms REAL NOT NULL,
                        fsm_ms REAL NOT NULL,
                        tts_ms REAL NOT NULL,
                        total_ms REAL NOT NULL,
                        stt_audio_sec REAL NOT NULL,
                        llm_input_tokens INTEGER NOT NULL,
                        llm_output_tokens INTEGER NOT NULL,
                        tts_chars INTEGER NOT NULL,
                        cost_inr REAL NOT NULL,
                        cost_usd REAL NOT NULL,
                        cache_hit INTEGER NOT NULL,
                        fsm_state TEXT NOT NULL,
                        timestamp TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS citizen_sessions (
                        session_id TEXT PRIMARY KEY,
                        session_json TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
                conn.commit()
            finally:
                self._close_if_needed(conn)

    def record_turn(self, entry: TurnTelemetry) -> None:
        """Persist a single turn telemetry record to SQLite."""
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO turn_telemetry (
                        session_id, turn_index, stt_ms, llm_ms, fsm_ms, tts_ms, total_ms,
                        stt_audio_sec, llm_input_tokens, llm_output_tokens, tts_chars,
                        cost_inr, cost_usd, cache_hit, fsm_state, timestamp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entry.session_id,
                        entry.turn_index,
                        entry.stt_ms,
                        entry.llm_ms,
                        entry.fsm_ms,
                        entry.tts_ms,
                        entry.total_ms,
                        entry.stt_audio_sec,
                        entry.llm_input_tokens,
                        entry.llm_output_tokens,
                        entry.tts_chars,
                        entry.cost_inr,
                        entry.cost_usd,
                        1 if entry.cache_hit else 0,
                        entry.fsm_state,
                        entry.timestamp,
                    ),
                )
                conn.commit()
            finally:
                self._close_if_needed(conn)

    def save_session(self, session: CitizenSession) -> None:
        """Persist or update a CitizenSession snapshot for reconnect & audit export."""
        session.updated_at = datetime.now(UTC)
        payload = session.model_dump_json()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO citizen_sessions (session_id, session_json, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(session_id) DO UPDATE SET
                        session_json = excluded.session_json,
                        updated_at = excluded.updated_at
                    """,
                    (session.session_id, payload, session.updated_at.isoformat()),
                )
                conn.commit()
            finally:
                self._close_if_needed(conn)

    def load_session(self, session_id: str) -> CitizenSession | None:
        """Load a saved session. One that an older version saved cannot be read, so start afresh."""
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT session_json FROM citizen_sessions WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
            finally:
                self._close_if_needed(conn)
        if row is None:
            return None
        try:
            return CitizenSession.model_validate_json(row[0])
        except ValidationError:
            return None

    def get_session_telemetry(self, session_id: str) -> list[dict[str, Any]]:
        """Return ordered turn telemetry records for a specific session."""
        with self._lock:
            conn = self._connect()
            try:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    "SELECT * FROM turn_telemetry WHERE session_id = ? ORDER BY turn_index ASC, id ASC",
                    (session_id,),
                ).fetchall()
            finally:
                self._close_if_needed(conn)
        return [
            {**dict(row), "cache_hit": bool(row["cache_hit"])}
            for row in rows
        ]

    def get_summary(self) -> dict[str, Any]:
        """Return global latency and cost summary across all recorded turns."""
        with self._lock:
            conn = self._connect()
            try:
                conn.row_factory = sqlite3.Row
                rows = conn.execute(
                    "SELECT session_id, total_ms, cost_inr, cost_usd, cache_hit FROM turn_telemetry"
                ).fetchall()
                session_count_row = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM citizen_sessions"
                ).fetchone()
            finally:
                self._close_if_needed(conn)

        total_turns = len(rows)
        total_sessions = int(session_count_row["cnt"]) if session_count_row else 0
        if total_turns == 0:
            return {
                "total_sessions": total_sessions,
                "total_turns": 0,
                "avg_total_ms": 0.0,
                "median_total_ms": 0.0,
                "total_cost_inr": 0.0,
                "total_cost_usd": 0.0,
                "cache_hit_rate": 0.0,
            }

        totals_ms = [float(r["total_ms"]) for r in rows]
        total_inr = sum(float(r["cost_inr"]) for r in rows)
        total_usd = sum(float(r["cost_usd"]) for r in rows)
        cache_hits = sum(1 for r in rows if r["cache_hit"])
        return {
            "total_sessions": total_sessions,
            "total_turns": total_turns,
            "avg_total_ms": round(sum(totals_ms) / total_turns, 2),
            "median_total_ms": round(statistics.median(totals_ms), 2),
            "total_cost_inr": round(total_inr, 4),
            "total_cost_usd": round(total_usd, 6),
            "cache_hit_rate": round(cache_hits / total_turns, 3),
        }

    def export_session_audit(self, session_id: str) -> dict[str, Any] | None:
        """Export complete downloadable JSON audit bundle for a session."""
        session = self.load_session(session_id)
        if session is None:
            return None
        turns = self.get_session_telemetry(session_id)
        total_cost_inr = round(sum(t["cost_inr"] for t in turns), 4)
        total_cost_usd = round(sum(t["cost_usd"] for t in turns), 6)
        return {
            "session": json.loads(session.model_dump_json()),
            "telemetry_turns": turns,
            "total_cost_inr": total_cost_inr,
            "total_cost_usd": total_cost_usd,
        }

    @staticmethod
    def to_dict(entry: TurnTelemetry) -> dict[str, Any]:
        """Serialize a TurnTelemetry dataclass to dict."""
        return asdict(entry)
