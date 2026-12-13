"""SQLite persistence for cycles, experiments, settings, and events."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    """Small SQLite-backed event and experiment store."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS cycles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    status TEXT NOT NULL,
                    baseline_score REAL,
                    candidate_score REAL,
                    accepted INTEGER NOT NULL DEFAULT 0,
                    summary TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS experiments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cycle_id INTEGER NOT NULL REFERENCES cycles(id),
                    name TEXT NOT NULL,
                    baseline_json TEXT NOT NULL,
                    candidate_json TEXT NOT NULL,
                    metrics_json TEXT NOT NULL,
                    accepted INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    level TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    message TEXT NOT NULL,
                    details_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
        self.log_event("INFO", "store_initialized", "EVO storage is ready.")

    def log_event(
        self,
        level: str,
        event_type: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        with self.connection() as connection:
            connection.execute(
                """
                INSERT INTO events
                    (occurred_at, level, event_type, message, details_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    utc_now(),
                    level,
                    event_type,
                    message,
                    json.dumps(details or {}, ensure_ascii=False),
                ),
            )

    def start_cycle(self) -> int:
        with self.connection() as connection:
            cursor = connection.execute(
                "INSERT INTO cycles (started_at, status) VALUES (?, ?)",
                (utc_now(), "running"),
            )
            return int(cursor.lastrowid)

    def finish_cycle(
        self,
        cycle_id: int,
        *,
        status: str,
        baseline_score: float | None,
        candidate_score: float | None,
        accepted: bool,
        summary: str,
    ) -> None:
        with self.connection() as connection:
            connection.execute(
                """
                UPDATE cycles
                SET finished_at = ?, status = ?, baseline_score = ?,
                    candidate_score = ?, accepted = ?, summary = ?
                WHERE id = ?
                """,
                (
                    utc_now(),
                    status,
                    baseline_score,
                    candidate_score,
                    int(accepted),
                    summary,
                    cycle_id,
                ),
            )

    def recover_interrupted_cycles(self) -> int:
        """Mark orphaned running cycles as interrupted, with an audit event.

        This is an explicit recovery operation. Call it only after confirming
        that no EVO cycle is currently running, so an active cycle is not
        mistaken for an abandoned one.
        """
        summary = (
            "Marked interrupted: no completion record was found. "
            "The experiment result, if any, was not assumed to be successful."
        )
        with self.connection() as connection:
            cursor = connection.execute(
                """
                UPDATE cycles
                SET finished_at = ?, status = 'interrupted',
                    accepted = 0, summary = ?
                WHERE status = 'running'
                """,
                (utc_now(), summary),
            )
            recovered = int(cursor.rowcount)
            if recovered:
                connection.execute(
                    """
                    INSERT INTO events
                        (occurred_at, level, event_type, message, details_json)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        utc_now(),
                        "WARNING",
                        "cycles_recovered",
                        f"Recovered {recovered} interrupted cycle(s).",
                        json.dumps({"recovered_cycles": recovered}),
                    ),
                )
            return recovered

    def record_experiment(
        self,
        cycle_id: int,
        *,
        name: str,
        baseline: dict[str, Any],
        candidate: dict[str, Any],
        metrics: dict[str, Any],
        accepted: bool,
    ) -> int:
        with self.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO experiments
                    (cycle_id, name, baseline_json, candidate_json,
                     metrics_json, accepted, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cycle_id,
                    name,
                    json.dumps(baseline, ensure_ascii=False),
                    json.dumps(candidate, ensure_ascii=False),
                    json.dumps(metrics, ensure_ascii=False),
                    int(accepted),
                    utc_now(),
                ),
            )
            return int(cursor.lastrowid)

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT value_json FROM settings WHERE key = ?", (key,)
            ).fetchone()
        if row is None:
            return default
        return json.loads(row["value_json"])

    def set_setting(self, key: str, value: Any) -> None:
        with self.connection() as connection:
            connection.execute(
                """
                INSERT INTO settings (key, value_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value_json = excluded.value_json,
                    updated_at = excluded.updated_at
                """,
                (key, json.dumps(value, ensure_ascii=False), utc_now()),
            )

    def status(self) -> dict[str, Any]:
        with self.connection() as connection:
            cycles = connection.execute(
                """
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN accepted = 1 THEN 1 ELSE 0 END) AS accepted,
                       SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS failed,
                       SUM(CASE WHEN status = 'interrupted' THEN 1 ELSE 0 END) AS interrupted
                FROM cycles
                """
            ).fetchone()
            experiments = connection.execute(
                "SELECT COUNT(*) AS total FROM experiments"
            ).fetchone()
            events = connection.execute(
                "SELECT COUNT(*) AS total FROM events"
            ).fetchone()
        return {
            "cycles": int(cycles["total"] or 0),
            "accepted_cycles": int(cycles["accepted"] or 0),
            "failed_cycles": int(cycles["failed"] or 0),
            "interrupted_cycles": int(cycles["interrupted"] or 0),
            "experiments": int(experiments["total"] or 0),
            "events": int(events["total"] or 0),
        }

    def recent_cycles(self, limit: int = 10) -> list[dict[str, Any]]:
        with self.connection() as connection:
            rows = connection.execute(
                """
                SELECT id, started_at, finished_at, status, baseline_score,
                       candidate_score, accepted, summary
                FROM cycles ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def recent_experiments(self, limit: int = 10) -> list[dict[str, Any]]:
        with self.connection() as connection:
            rows = connection.execute(
                """
                SELECT id, cycle_id, name, baseline_json, candidate_json,
                       metrics_json, accepted, created_at
                FROM experiments ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]
