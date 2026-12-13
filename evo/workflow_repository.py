"""Persistent, resumable proposal-to-evidence workflow records for EVO 1.1.

This repository stores workflow state and an append-only hash-chained event log
in the same SQLite database as proposals, reviews, decisions, and plans.
It never schedules work or executes proposal content.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import uuid
from typing import Any, Iterator

GENESIS = "0" * 64
SCHEMA_VERSION = 1
STATES = {"received", "reviewed", "accepted", "planned", "approved", "completed", "rejected", "blocked"}
TRANSITIONS = {
    "received": {"reviewed"},
    "reviewed": {"accepted", "rejected"},
    "accepted": {"planned"},
    "planned": {"approved"},
    "approved": {"completed", "blocked"},
    "blocked": {"planned"},
    "completed": set(),
    "rejected": set(),
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _event_hash(body: dict[str, Any]) -> str:
    return sha256(_canonical(body).encode("utf-8")).hexdigest()


class WorkflowRepository:
    """SQLite-backed workflow repository sharing EVO's primary database."""

    def __init__(self, database_path: str | Path):
        self.path = Path(database_path)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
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
        with self._connection() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS evo_workflow_meta (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    schema_version INTEGER NOT NULL
                );
                INSERT OR IGNORE INTO evo_workflow_meta(singleton, schema_version) VALUES (1, 1);
                CREATE TABLE IF NOT EXISTS research_workflows (
                    workflow_id TEXT PRIMARY KEY,
                    proposal_id TEXT NOT NULL REFERENCES proposals(proposal_id),
                    proposal_fingerprint TEXT NOT NULL,
                    review_id INTEGER NOT NULL REFERENCES proposal_reviews(id),
                    decision_id INTEGER NOT NULL REFERENCES proposal_decisions(id),
                    plan_id INTEGER NOT NULL REFERENCES experiment_plans(id),
                    state TEXT NOT NULL CHECK (state IN ('received','reviewed','accepted','planned','approved','completed','rejected','blocked')),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(proposal_id, plan_id)
                );
                CREATE TABLE IF NOT EXISTS research_workflow_events (
                    workflow_id TEXT NOT NULL REFERENCES research_workflows(workflow_id),
                    sequence INTEGER NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    from_state TEXT NOT NULL,
                    to_state TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    rationale TEXT NOT NULL,
                    evidence_ref TEXT,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(workflow_id, sequence),
                    UNIQUE(workflow_id, event_hash)
                );
                CREATE TRIGGER IF NOT EXISTS research_workflow_events_no_update
                BEFORE UPDATE ON research_workflow_events
                BEGIN SELECT RAISE(ABORT, 'workflow events are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS research_workflow_events_no_delete
                BEFORE DELETE ON research_workflow_events
                BEGIN SELECT RAISE(ABORT, 'workflow events are immutable'); END;
            """)
            version = connection.execute("SELECT schema_version FROM evo_workflow_meta WHERE singleton=1").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError(f"Workflow schema {version} is newer than this EVO build supports.")

    def start(self, proposal_id: str) -> tuple[dict[str, Any], bool]:
        """Start or return the workflow for the latest accepted plan of a proposal."""
        self.initialize()
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            proposal = connection.execute(
                "SELECT fingerprint FROM proposals WHERE proposal_id=?", (proposal_id,)
            ).fetchone()
            if proposal is None:
                raise ValueError("proposal not found")
            decision = connection.execute(
                """SELECT * FROM proposal_decisions WHERE proposal_id=? AND proposal_fingerprint=?
                   ORDER BY id DESC LIMIT 1""", (proposal_id, proposal["fingerprint"])
            ).fetchone()
            if decision is None or decision["decision"] != "accept":
                raise ValueError("the latest human decision must be accept")
            latest_review = connection.execute(
                """SELECT id FROM proposal_reviews WHERE proposal_id=? AND proposal_fingerprint=?
                   ORDER BY id DESC LIMIT 1""", (proposal_id, proposal["fingerprint"])
            ).fetchone()
            if latest_review is None or latest_review["id"] != decision["review_id"]:
                raise ValueError("the accepted decision must reference the latest review")
            plan = connection.execute(
                """SELECT * FROM experiment_plans WHERE proposal_id=? AND proposal_fingerprint=?
                   AND review_id=? AND decision_id=? ORDER BY id DESC LIMIT 1""",
                (proposal_id, proposal["fingerprint"], decision["review_id"], decision["id"])
            ).fetchone()
            if plan is None:
                raise ValueError("an experiment plan for the latest accepted decision is required")
            plan_payload = json.loads(plan["plan_json"])
            if plan_payload.get("execution_authorized") is not False or plan_payload.get("status") != "draft":
                raise ValueError("only a non-executable draft plan can enter a workflow")
            existing = connection.execute(
                "SELECT * FROM research_workflows WHERE proposal_id=? AND plan_id=?",
                (proposal_id, plan["id"])
            ).fetchone()
            if existing:
                return self._record(connection, existing["workflow_id"]), False
            now = _now()
            workflow_id = str(uuid.uuid4())
            connection.execute(
                """INSERT INTO research_workflows
                   (workflow_id,proposal_id,proposal_fingerprint,review_id,decision_id,plan_id,state,created_at,updated_at)
                   VALUES (?,?,?,?,?,?,'planned',?,?)""",
                (workflow_id, proposal_id, proposal["fingerprint"], decision["review_id"], decision["id"], plan["id"], now, now)
            )
            return self._record(connection, workflow_id), True

    def _record(self, connection: sqlite3.Connection, workflow_id: str) -> dict[str, Any]:
        row = connection.execute("SELECT * FROM research_workflows WHERE workflow_id=?", (workflow_id,)).fetchone()
        if row is None:
            raise ValueError("workflow not found")
        events = connection.execute(
            "SELECT * FROM research_workflow_events WHERE workflow_id=? ORDER BY sequence",
            (workflow_id,)
        ).fetchall()
        result = dict(row)
        result["events"] = [dict(event) for event in events]
        result["history_valid"] = self._verify_record(result)
        return result

    @staticmethod
    def _verify_record(record: dict[str, Any]) -> bool:
        state = "planned"
        previous = GENESIS
        for expected, event in enumerate(record["events"], 1):
            body = {
                "workflow_id": record["workflow_id"], "sequence": event["sequence"],
                "previous_hash": event["previous_hash"], "from_state": event["from_state"],
                "to_state": event["to_state"], "actor": event["actor"],
                "rationale": event["rationale"], "evidence_ref": event["evidence_ref"],
                "created_at": event["created_at"],
            }
            if (event["sequence"] != expected or event["previous_hash"] != previous
                    or event["from_state"] != state or event["to_state"] not in TRANSITIONS.get(state, set())
                    or _event_hash(body) != event["event_hash"]):
                return False
            if event["to_state"] == "approved" and not event["rationale"].strip():
                return False
            if event["to_state"] == "completed" and not event["evidence_ref"]:
                return False
            if event["to_state"] != "completed" and event["evidence_ref"] is not None:
                return False
            state = event["to_state"]
            previous = event["event_hash"]
        return state == record["state"]

    def get(self, workflow_id: str) -> dict[str, Any]:
        self.initialize()
        with self._connection() as connection:
            return self._record(connection, workflow_id)

    def list(self, limit: int = 50) -> list[dict[str, Any]]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
            raise ValueError("workflow limit must be between 1 and 200")
        self.initialize()
        with self._connection() as connection:
            ids = connection.execute(
                "SELECT workflow_id FROM research_workflows ORDER BY created_at DESC, workflow_id LIMIT ?",
                (limit,)
            ).fetchall()
            return [self._record(connection, row["workflow_id"]) for row in ids]

    def transition(self, workflow_id: str, target: str, *, actor: str, rationale: str,
                   human_approval: bool = False, evidence_ref: str | None = None) -> dict[str, Any]:
        self.initialize()
        if target not in STATES:
            raise ValueError("unknown workflow state")
        if not isinstance(actor, str) or not 1 <= len(actor.strip()) <= 80:
            raise ValueError("actor must contain 1 to 80 characters")
        if not isinstance(rationale, str) or not 1 <= len(rationale.strip()) <= 2000:
            raise ValueError("rationale must contain 1 to 2000 characters")
        if target == "approved" and human_approval is not True:
            raise ValueError("approved state requires explicit human_approval=True")
        if target != "approved" and human_approval:
            raise ValueError("human_approval flag is only valid for approval transition")
        if target == "completed" and (not isinstance(evidence_ref, str) or not evidence_ref.strip()):
            raise ValueError("completion requires an evidence_ref")
        if target != "completed" and evidence_ref is not None:
            raise ValueError("evidence_ref is only valid when completing a workflow")
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            record = self._record(connection, workflow_id)
            if not record["history_valid"]:
                raise ValueError("workflow history integrity check failed")
            current = record["state"]
            if target not in TRANSITIONS[current]:
                raise ValueError(f"transition {current} -> {target} is not allowed")
            sequence = len(record["events"]) + 1
            previous = record["events"][-1]["event_hash"] if record["events"] else GENESIS
            created_at = _now()
            body = {
                "workflow_id": workflow_id, "sequence": sequence, "previous_hash": previous,
                "from_state": current, "to_state": target, "actor": actor.strip(),
                "rationale": rationale.strip(), "evidence_ref": evidence_ref, "created_at": created_at,
            }
            digest = _event_hash(body)
            connection.execute(
                """INSERT INTO research_workflow_events
                   (workflow_id,sequence,previous_hash,event_hash,from_state,to_state,actor,rationale,evidence_ref,created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (workflow_id, sequence, previous, digest, current, target, actor.strip(),
                 rationale.strip(), evidence_ref, created_at)
            )
            connection.execute(
                "UPDATE research_workflows SET state=?,updated_at=? WHERE workflow_id=? AND state=?",
                (target, created_at, workflow_id, current)
            )
            return self._record(connection, workflow_id)

    def export(self, workflow_id: str) -> dict[str, Any]:
        record = self.get(workflow_id)
        if not record["history_valid"]:
            raise ValueError("cannot export a workflow with an invalid history")
        return {"format": "evo-workflow-export", "version": 1, "workflow": record}

    def import_record(self, payload: Any) -> tuple[dict[str, Any], bool]:
        if not isinstance(payload, dict) or set(payload) != {"format", "version", "workflow"}:
            raise ValueError("invalid workflow export envelope")
        if payload["format"] != "evo-workflow-export" or payload["version"] != 1:
            raise ValueError("unsupported workflow export format or version")
        record = payload["workflow"]
        required = {"workflow_id", "proposal_id", "proposal_fingerprint", "review_id",
                    "decision_id", "plan_id", "state", "created_at", "updated_at", "events", "history_valid"}
        if not isinstance(record, dict) or set(record) != required or not isinstance(record["events"], list):
            raise ValueError("invalid workflow record")
        for field in ("workflow_id", "proposal_id", "proposal_fingerprint", "created_at", "updated_at"):
            if not isinstance(record[field], str) or not record[field].strip():
                raise ValueError(f"workflow {field} must be non-empty text")
        for field in ("review_id", "decision_id", "plan_id"):
            if isinstance(record[field], bool) or not isinstance(record[field], int) or record[field] < 1:
                raise ValueError(f"workflow {field} must be a positive integer")
        if record["state"] not in STATES or record["history_valid"] is not True:
            raise ValueError("invalid workflow state or integrity marker")
        event_fields = {"workflow_id", "sequence", "previous_hash", "event_hash", "from_state", "to_state",
                        "actor", "rationale", "evidence_ref", "created_at"}
        for event in record["events"]:
            if not isinstance(event, dict) or set(event) != event_fields:
                raise ValueError("invalid workflow event shape")
            if (event["workflow_id"] != record["workflow_id"]
                    or isinstance(event["sequence"], bool) or not isinstance(event["sequence"], int)
                    or not isinstance(event["actor"], str) or not event["actor"].strip()
                    or not isinstance(event["rationale"], str) or not event["rationale"].strip()
                    or not isinstance(event["created_at"], str)
                    or not isinstance(event["previous_hash"], str)
                    or not isinstance(event["event_hash"], str)
                    or not isinstance(event["from_state"], str)
                    or not isinstance(event["to_state"], str)
                    or (event["evidence_ref"] is not None and not isinstance(event["evidence_ref"], str))):
                raise ValueError("invalid workflow event values")
        if not self._verify_record(record):
            raise ValueError("workflow export failed integrity verification")
        self.initialize()
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT workflow_id FROM research_workflows WHERE workflow_id=?",
                (record["workflow_id"],)
            ).fetchone()
            if existing:
                current = self._record(connection, record["workflow_id"])
                if current != record:
                    raise ValueError("workflow ID already exists with different content")
                return current, False
            refs = connection.execute(
                """SELECT p.fingerprint, r.id AS review_id, d.id AS decision_id, ep.id AS plan_id,
                          d.decision, ep.plan_json
                   FROM proposals p
                   JOIN proposal_reviews r
                     ON r.proposal_id=p.proposal_id AND r.proposal_fingerprint=p.fingerprint
                   JOIN proposal_decisions d
                     ON d.proposal_id=p.proposal_id AND d.proposal_fingerprint=p.fingerprint
                    AND d.review_id=r.id
                   JOIN experiment_plans ep
                     ON ep.proposal_id=p.proposal_id AND ep.proposal_fingerprint=p.fingerprint
                    AND ep.review_id=r.id AND ep.decision_id=d.id
                   WHERE p.proposal_id=? AND r.id=? AND d.id=? AND ep.id=?""",
                (record["proposal_id"], record["review_id"], record["decision_id"], record["plan_id"])
            ).fetchone()
            if (refs is None or refs["fingerprint"] != record["proposal_fingerprint"]
                    or refs["decision"] != "accept"):
                raise ValueError("referenced proposal, review, accepted decision, and plan must exist locally")
            imported_plan = json.loads(refs["plan_json"])
            if imported_plan.get("execution_authorized") is not False or imported_plan.get("status") != "draft":
                raise ValueError("referenced experiment plan must remain a non-executable draft")
            connection.execute(
                """INSERT INTO research_workflows
                   (workflow_id,proposal_id,proposal_fingerprint,review_id,decision_id,plan_id,state,created_at,updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (record["workflow_id"], record["proposal_id"], record["proposal_fingerprint"],
                 record["review_id"], record["decision_id"], record["plan_id"], "planned",
                 record["created_at"], record["created_at"])
            )
            for event in record["events"]:
                connection.execute(
                    """INSERT INTO research_workflow_events
                       (workflow_id,sequence,previous_hash,event_hash,from_state,to_state,actor,rationale,evidence_ref,created_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (record["workflow_id"], event["sequence"], event["previous_hash"], event["event_hash"],
                     event["from_state"], event["to_state"], event["actor"], event["rationale"],
                     event["evidence_ref"], event["created_at"])
                )
            connection.execute(
                "UPDATE research_workflows SET state=?,updated_at=? WHERE workflow_id=?",
                (record["state"], record["updated_at"], record["workflow_id"])
            )
            imported = self._record(connection, record["workflow_id"])
            if not imported["history_valid"]:
                raise ValueError("imported workflow failed post-write verification")
            return imported, True
