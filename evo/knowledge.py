"""Append-only, hash-chained evidence memory for reproducible research notes."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any

GENESIS = "0" * 64
MAX_RECORD_BYTES = 32 * 1024


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


class EvidenceLedger:
    """Small local ledger; SQLite transactions serialize concurrent appends."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path, timeout=10) as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS evidence_records (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    record_id TEXT NOT NULL UNIQUE,
                    created_ns INTEGER NOT NULL,
                    source TEXT NOT NULL,
                    tags_json TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    payload_hash TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    chain_hash TEXT NOT NULL UNIQUE
                )
            """)
            connection.execute("""
                CREATE TRIGGER IF NOT EXISTS evidence_no_update
                BEFORE UPDATE ON evidence_records
                BEGIN SELECT RAISE(ABORT, 'evidence records are append-only'); END
            """)
            connection.execute("""
                CREATE TRIGGER IF NOT EXISTS evidence_no_delete
                BEFORE DELETE ON evidence_records
                BEGIN SELECT RAISE(ABORT, 'evidence records are append-only'); END
            """)

    def append(self, *, source: str, payload: dict[str, Any], tags: list[str] | None = None) -> dict[str, Any]:
        if not isinstance(source, str) or not 1 <= len(source.strip()) <= 80:
            raise ValueError("source must contain 1 to 80 characters")
        if not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object")
        normalized_tags = [] if tags is None else tags
        if not isinstance(normalized_tags, list) or len(normalized_tags) > 20:
            raise ValueError("tags must be a list of at most 20 strings")
        if any(not isinstance(tag, str) or not 1 <= len(tag.strip()) <= 40 for tag in normalized_tags):
            raise ValueError("each tag must contain 1 to 40 characters")
        try:
            payload_json = _canonical(payload)
            tags_json = _canonical(normalized_tags)
        except (TypeError, ValueError) as exc:
            raise ValueError("payload and tags must be finite JSON data") from exc
        if len(payload_json.encode("utf-8")) > MAX_RECORD_BYTES:
            raise ValueError("payload exceeds the 32 KiB limit")

        self.initialize()
        with sqlite3.connect(self.path, timeout=10, isolation_level=None) as connection:
            connection.execute("BEGIN IMMEDIATE")
            previous = connection.execute(
                "SELECT chain_hash FROM evidence_records ORDER BY sequence DESC LIMIT 1"
            ).fetchone()
            previous_hash = previous[0] if previous else GENESIS
            payload_hash = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
            created_ns = time.time_ns()
            record_id = str(uuid.uuid4())
            envelope = {
                "record_id": record_id,
                "created_ns": created_ns,
                "source": source.strip(),
                "tags_json": tags_json,
                "payload_hash": payload_hash,
                "previous_hash": previous_hash,
            }
            chain_hash = hashlib.sha256(_canonical(envelope).encode("utf-8")).hexdigest()
            cursor = connection.execute(
                """INSERT INTO evidence_records
                (record_id, created_ns, source, tags_json, payload_json, payload_hash, previous_hash, chain_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (record_id, created_ns, source.strip(), tags_json, payload_json, payload_hash, previous_hash, chain_hash),
            )
            sequence = cursor.lastrowid
            connection.commit()
        return {
            "sequence": sequence, "record_id": record_id, "created_ns": created_ns,
            "source": source.strip(), "tags": normalized_tags, "payload": payload,
            "payload_hash": payload_hash, "previous_hash": previous_hash, "chain_hash": chain_hash,
        }

    def records(self, limit: int = 100) -> list[dict[str, Any]]:
        if isinstance(limit, bool) or not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        self.initialize()
        with sqlite3.connect(self.path, timeout=10) as connection:
            rows = connection.execute(
                """SELECT sequence, record_id, created_ns, source, tags_json, payload_json,
                payload_hash, previous_hash, chain_hash
                FROM evidence_records ORDER BY sequence DESC LIMIT ?""", (limit,)
            ).fetchall()
        return [{
            "sequence": row[0], "record_id": row[1], "created_ns": row[2], "source": row[3],
            "tags": json.loads(row[4]), "payload": json.loads(row[5]), "payload_hash": row[6],
            "previous_hash": row[7], "chain_hash": row[8],
        } for row in rows]

    def verify(self) -> dict[str, Any]:
        self.initialize()
        with sqlite3.connect(self.path, timeout=10) as connection:
            rows = connection.execute(
                """SELECT sequence, record_id, created_ns, source, tags_json, payload_json,
                payload_hash, previous_hash, chain_hash
                FROM evidence_records ORDER BY sequence ASC"""
            ).fetchall()
        previous_hash = GENESIS
        for expected_sequence, row in enumerate(rows, start=1):
            sequence, record_id, created_ns, source, tags_json, payload_json, payload_hash, stored_previous, chain_hash = row
            actual_payload_hash = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
            envelope = {
                "record_id": record_id, "created_ns": created_ns, "source": source,
                "tags_json": tags_json, "payload_hash": payload_hash, "previous_hash": stored_previous,
            }
            actual_chain_hash = hashlib.sha256(_canonical(envelope).encode("utf-8")).hexdigest()
            if sequence != expected_sequence or stored_previous != previous_hash or actual_payload_hash != payload_hash or actual_chain_hash != chain_hash:
                return {"valid": False, "records_checked": expected_sequence - 1, "failed_sequence": sequence}
            previous_hash = chain_hash
        return {"valid": True, "records_checked": len(rows), "head_hash": previous_hash}
