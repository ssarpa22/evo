"""SQLite persistence for cycles, experiments, proposals, settings, and events."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator

from .proposals import Proposal
from .workflow import Workflow, WorkflowEvent


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    """Small SQLite-backed event, proposal, and experiment store."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    @contextmanager
    def exclusive_operation(self) -> Iterator[None]:
        """Prevent overlapping optimization and recovery operations.

        Uses an OS-level advisory file lock. It is released automatically if
        the process exits or crashes; the small lock file itself may remain.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = self.path.with_suffix(self.path.suffix + ".lock")
        with lock_path.open("a+b") as handle:
            handle.seek(0, 2)
            if handle.tell() == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            try:
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except (OSError, BlockingIOError) as exc:
                raise RuntimeError(
                    "Another EVO cycle or recovery operation is already active."
                ) from exc
            try:
                yield
            finally:
                handle.seek(0)
                if __import__("os").name == "nt":
                    import msvcrt

                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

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
            current_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if current_version > 4:
                raise RuntimeError(
                    f"Database schema {current_version} is newer than this EVO build supports."
                )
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

                CREATE TABLE IF NOT EXISTS proposals (
                    proposal_id TEXT PRIMARY KEY,
                    fingerprint TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    created_by TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'received',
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
            if current_version < 1:
                connection.execute("PRAGMA user_version = 1")

            if current_version < 2:
                connection.execute(
                    """
                    CREATE TABLE proposal_reviews (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        proposal_id TEXT NOT NULL REFERENCES proposals(proposal_id),
                        proposal_fingerprint TEXT NOT NULL,
                        rubric_version TEXT NOT NULL,
                        result_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        UNIQUE (proposal_id, proposal_fingerprint, rubric_version)
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE TABLE proposal_decisions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        proposal_id TEXT NOT NULL REFERENCES proposals(proposal_id),
                        proposal_fingerprint TEXT NOT NULL,
                        review_id INTEGER NOT NULL REFERENCES proposal_reviews(id),
                        decision TEXT NOT NULL CHECK (decision IN ('accept', 'reject', 'revise')),
                        actor TEXT NOT NULL,
                        rationale TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE TRIGGER proposal_reviews_no_update
                    BEFORE UPDATE ON proposal_reviews
                    BEGIN SELECT RAISE(ABORT, 'proposal reviews are immutable'); END
                    """
                )
                connection.execute(
                    """
                    CREATE TRIGGER proposal_reviews_no_delete
                    BEFORE DELETE ON proposal_reviews
                    BEGIN SELECT RAISE(ABORT, 'proposal reviews are immutable'); END
                    """
                )
                connection.execute(
                    """
                    CREATE TRIGGER proposal_decisions_no_update
                    BEFORE UPDATE ON proposal_decisions
                    BEGIN SELECT RAISE(ABORT, 'proposal decisions are immutable'); END
                    """
                )
                connection.execute(
                    """
                    CREATE TRIGGER proposal_decisions_no_delete
                    BEFORE DELETE ON proposal_decisions
                    BEGIN SELECT RAISE(ABORT, 'proposal decisions are immutable'); END
                    """
                )
                connection.execute("PRAGMA user_version = 2")

            if current_version < 3:
                connection.execute(
                    """
                    CREATE TABLE experiment_plans (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        proposal_id TEXT NOT NULL REFERENCES proposals(proposal_id),
                        proposal_fingerprint TEXT NOT NULL,
                        review_id INTEGER NOT NULL REFERENCES proposal_reviews(id),
                        decision_id INTEGER NOT NULL REFERENCES proposal_decisions(id),
                        plan_version TEXT NOT NULL,
                        plan_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        UNIQUE (proposal_id, proposal_fingerprint, review_id, decision_id, plan_version)
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE TRIGGER experiment_plans_no_update
                    BEFORE UPDATE ON experiment_plans
                    BEGIN SELECT RAISE(ABORT, 'experiment plans are immutable'); END
                    """
                )
                connection.execute(
                    """
                    CREATE TRIGGER experiment_plans_no_delete
                    BEFORE DELETE ON experiment_plans
                    BEGIN SELECT RAISE(ABORT, 'experiment plans are immutable'); END
                    """
                )
                connection.execute("PRAGMA user_version = 3")

            if current_version < 4:
                connection.execute(
                    """
                    CREATE TABLE workflows (
                        workflow_id TEXT PRIMARY KEY,
                        proposal_id TEXT NOT NULL UNIQUE REFERENCES proposals(proposal_id),
                        created_at TEXT NOT NULL
                    )
                    """
                )
                connection.execute(
                    """
                    CREATE TABLE workflow_events (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        workflow_id TEXT NOT NULL REFERENCES workflows(workflow_id),
                        sequence INTEGER NOT NULL,
                        previous_hash TEXT NOT NULL,
                        event_hash TEXT NOT NULL UNIQUE,
                        from_state TEXT NOT NULL,
                        to_state TEXT NOT NULL,
                        actor TEXT NOT NULL,
                        rationale TEXT NOT NULL,
                        evidence_ref TEXT,
                        review_id INTEGER REFERENCES proposal_reviews(id),
                        decision_id INTEGER REFERENCES proposal_decisions(id),
                        plan_id INTEGER REFERENCES experiment_plans(id),
                        created_at TEXT NOT NULL,
                        UNIQUE (workflow_id, sequence)
                    )
                    """
                )
                for table, label in (("workflows", "workflows"), ("workflow_events", "workflow events")):
                    for action in ("UPDATE", "DELETE"):
                        connection.execute(
                            f"""
                            CREATE TRIGGER {table}_no_{action.lower()}
                            BEFORE {action} ON {table}
                            BEGIN SELECT RAISE(ABORT, '{label} are immutable'); END
                            """
                        )
                connection.execute("PRAGMA user_version = 4")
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
                    json.dumps(details or {}, ensure_ascii=False, allow_nan=False),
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
        if status not in {"completed", "failed", "interrupted"}:
            raise ValueError("invalid cycle status")
        with self.connection() as connection:
            cursor = connection.execute(
                """
                UPDATE cycles
                SET finished_at = ?, status = ?, baseline_score = ?,
                    candidate_score = ?, accepted = ?, summary = ?
                WHERE id = ? AND status = 'running'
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
            if cursor.rowcount != 1:
                raise ValueError(f"cycle {cycle_id} is missing or no longer running")

    def recover_interrupted_cycles(self) -> int:
        """Recover cycles only while holding the same lock used by the engine."""
        with self.exclusive_operation():
            return self._recover_interrupted_cycles_locked()

    def _recover_interrupted_cycles_locked(self) -> int:
        """Mark orphaned running cycles as interrupted, with an audit event.

        Run only after confirming that no EVO process is active. This explicit
        operation is not a process lock and must not be used concurrently.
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

    def save_proposal(self, proposal: Proposal) -> tuple[dict[str, Any], bool]:
        """Persist a validated proposal; return (record, was_created).

        The unique content fingerprint makes repeated submissions idempotent.
        """
        payload_json = json.dumps(
            proposal.to_payload(),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        with self.connection() as connection:
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO proposals
                    (proposal_id, fingerprint, title, scope, created_by,
                     payload_json, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'received', ?)
                """,
                (
                    proposal.proposal_id,
                    proposal.fingerprint,
                    proposal.title,
                    proposal.scope,
                    proposal.created_by,
                    payload_json,
                    proposal.created_at,
                ),
            )
            created = cursor.rowcount == 1
            row = connection.execute(
                "SELECT * FROM proposals WHERE fingerprint = ?",
                (proposal.fingerprint,),
            ).fetchone()
            if row is None:
                raise RuntimeError("proposal persistence failed")
            if created:
                connection.execute(
                    """
                    INSERT INTO events
                        (occurred_at, level, event_type, message, details_json)
                    VALUES (?, 'INFO', 'proposal_received', ?, ?)
                    """,
                    (
                        utc_now(),
                        f"Received proposal: {proposal.title}",
                        json.dumps(
                            {"proposal_id": row["proposal_id"], "scope": proposal.scope},
                            ensure_ascii=False,
                        ),
                    ),
                )
            return dict(row), created

    def get_proposal(self, proposal_id: str) -> dict[str, Any] | None:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT * FROM proposals WHERE proposal_id = ?", (proposal_id,)
            ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["payload"] = json.loads(result.pop("payload_json"))
        return result

    def recent_proposals(self, limit: int = 10) -> list[dict[str, Any]]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("proposal limit must be between 1 and 100")
        with self.connection() as connection:
            rows = connection.execute(
                """
                SELECT proposal_id, fingerprint, title, scope, created_by,
                       status, created_at
                FROM proposals ORDER BY created_at DESC, proposal_id LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def record_proposal_review(
        self, proposal_id: str, result: dict[str, Any]
    ) -> tuple[dict[str, Any], bool]:
        """Store one immutable evaluation snapshot per proposal fingerprint and rubric."""
        encoded = json.dumps(
            result, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        rubric_version = result.get("rubric_version")
        if not isinstance(rubric_version, str) or not rubric_version:
            raise ValueError("review result must include a rubric_version")
        with self.connection() as connection:
            proposal = connection.execute(
                "SELECT fingerprint FROM proposals WHERE proposal_id = ?", (proposal_id,)
            ).fetchone()
            if proposal is None:
                raise ValueError("proposal not found")
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO proposal_reviews
                    (proposal_id, proposal_fingerprint, rubric_version, result_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (proposal_id, proposal["fingerprint"], rubric_version, encoded, utc_now()),
            )
            created = cursor.rowcount == 1
            row = connection.execute(
                """
                SELECT * FROM proposal_reviews
                WHERE proposal_id = ? AND proposal_fingerprint = ? AND rubric_version = ?
                """,
                (proposal_id, proposal["fingerprint"], rubric_version),
            ).fetchone()
            if row is None:
                raise RuntimeError("proposal review persistence failed")
            record = dict(row)
            record["result"] = json.loads(record.pop("result_json"))
            if created:
                connection.execute(
                    """
                    INSERT INTO events
                        (occurred_at, level, event_type, message, details_json)
                    VALUES (?, 'INFO', 'proposal_reviewed', ?, ?)
                    """,
                    (
                        utc_now(),
                        f"Reviewed proposal {proposal_id}",
                        json.dumps(
                            {"proposal_id": proposal_id, "review_id": record["id"],
                             "rubric_version": rubric_version},
                            ensure_ascii=False,
                        ),
                    ),
                )
            return record, created

    def proposal_reviews(self, proposal_id: str) -> list[dict[str, Any]]:
        with self.connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM proposal_reviews
                WHERE proposal_id = ? ORDER BY id DESC
                """,
                (proposal_id,),
            ).fetchall()
        records = []
        for row in rows:
            record = dict(row)
            record["result"] = json.loads(record.pop("result_json"))
            records.append(record)
        return records

    def record_proposal_decision(
        self, proposal_id: str, *, decision: str, actor: str, rationale: str
    ) -> dict[str, Any]:
        """Append a human decision tied to the latest immutable review."""
        if decision not in {"accept", "reject", "revise"}:
            raise ValueError("decision must be accept, reject, or revise")
        if not isinstance(actor, str) or not actor.strip() or len(actor.strip()) > 80:
            raise ValueError("actor must contain 1 to 80 characters")
        if not isinstance(rationale, str) or not rationale.strip() or len(rationale.strip()) > 2000:
            raise ValueError("rationale must contain 1 to 2000 characters")
        with self.connection() as connection:
            proposal = connection.execute(
                "SELECT fingerprint FROM proposals WHERE proposal_id = ?", (proposal_id,)
            ).fetchone()
            if proposal is None:
                raise ValueError("proposal not found")
            review = connection.execute(
                """
                SELECT id FROM proposal_reviews
                WHERE proposal_id = ? AND proposal_fingerprint = ?
                ORDER BY id DESC LIMIT 1
                """,
                (proposal_id, proposal["fingerprint"]),
            ).fetchone()
            if review is None:
                raise ValueError("proposal must be reviewed before a decision is recorded")
            created_at = utc_now()
            cursor = connection.execute(
                """
                INSERT INTO proposal_decisions
                    (proposal_id, proposal_fingerprint, review_id, decision, actor, rationale, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    proposal_id, proposal["fingerprint"], review["id"], decision,
                    actor.strip(), rationale.strip(), created_at,
                ),
            )
            decision_id = int(cursor.lastrowid)
            connection.execute(
                """
                INSERT INTO events
                    (occurred_at, level, event_type, message, details_json)
                VALUES (?, 'INFO', 'proposal_decided', ?, ?)
                """,
                (
                    created_at,
                    f"Human decision '{decision}' recorded for proposal {proposal_id}",
                    json.dumps(
                        {"proposal_id": proposal_id, "decision_id": decision_id,
                         "review_id": review["id"], "decision": decision, "actor": actor.strip()},
                        ensure_ascii=False,
                    ),
                ),
            )
            row = connection.execute(
                "SELECT * FROM proposal_decisions WHERE id = ?", (decision_id,)
            ).fetchone()
            return dict(row)

    def proposal_decisions(self, proposal_id: str) -> list[dict[str, Any]]:
        with self.connection() as connection:
            rows = connection.execute(
                """
                SELECT * FROM proposal_decisions
                WHERE proposal_id = ? ORDER BY id DESC
                """,
                (proposal_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def create_experiment_plan(
        self, proposal_id: str, plan: dict[str, Any]
    ) -> tuple[dict[str, Any], bool]:
        """Persist a plan draft tied to the current accepted decision and review."""
        encoded = json.dumps(
            plan, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        with self.connection() as connection:
            proposal = connection.execute(
                "SELECT fingerprint FROM proposals WHERE proposal_id = ?", (proposal_id,)
            ).fetchone()
            if proposal is None:
                raise ValueError("proposal not found")
            fingerprint = proposal["fingerprint"]
            decision = connection.execute(
                """
                SELECT * FROM proposal_decisions
                WHERE proposal_id = ? AND proposal_fingerprint = ?
                ORDER BY id DESC LIMIT 1
                """,
                (proposal_id, fingerprint),
            ).fetchone()
            if decision is None or decision["decision"] != "accept":
                raise ValueError("the latest human decision must be accept")
            review = connection.execute(
                "SELECT id FROM proposal_reviews WHERE id = ? AND proposal_id = ? AND proposal_fingerprint = ?",
                (decision["review_id"], proposal_id, fingerprint),
            ).fetchone()
            if review is None:
                raise ValueError("accepted decision has no matching review")
            latest_review = connection.execute(
                """
                SELECT id FROM proposal_reviews
                WHERE proposal_id = ? AND proposal_fingerprint = ?
                ORDER BY id DESC LIMIT 1
                """,
                (proposal_id, fingerprint),
            ).fetchone()
            if latest_review is None or latest_review["id"] != review["id"]:
                raise ValueError("the accepted decision must reference the latest review")
            if not isinstance(plan, dict):
                raise ValueError("plan must be a JSON object")
            if plan.get("proposal_id") != proposal_id:
                raise ValueError("plan proposal_id does not match")
            if plan.get("proposal_fingerprint") != fingerprint:
                raise ValueError("plan does not match the current proposal fingerprint")
            if plan.get("review_id") != review["id"] or plan.get("decision_id") != decision["id"]:
                raise ValueError("plan references a stale review or decision")
            if plan.get("execution_authorized") is not False:
                raise ValueError("experiment plan must not authorize execution")
            plan_version = plan.get("plan_version")
            if not isinstance(plan_version, str) or not plan_version.strip():
                raise ValueError("plan must include a non-empty plan_version")
            if plan.get("status") != "draft":
                raise ValueError("experiment plan must remain a draft")
            created_at = utc_now()
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO experiment_plans
                    (proposal_id, proposal_fingerprint, review_id, decision_id, plan_version, plan_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (proposal_id, fingerprint, review["id"], decision["id"], plan_version, encoded, created_at),
            )
            created = cursor.rowcount == 1
            row = connection.execute(
                """
                SELECT * FROM experiment_plans
                WHERE proposal_id = ? AND proposal_fingerprint = ?
                  AND review_id = ? AND decision_id = ? AND plan_version = ?
                """,
                (proposal_id, fingerprint, review["id"], decision["id"], plan_version),
            ).fetchone()
            if row is None:
                raise RuntimeError("experiment plan persistence failed")
            record = dict(row)
            record["plan"] = json.loads(record.pop("plan_json"))
            if created:
                connection.execute(
                    """
                    INSERT INTO events
                        (occurred_at, level, event_type, message, details_json)
                    VALUES (?, 'INFO', 'experiment_plan_created', ?, ?)
                    """,
                    (
                        created_at,
                        f"Created experiment plan draft for proposal {proposal_id}",
                        json.dumps(
                            {"proposal_id": proposal_id, "plan_id": record["id"],
                             "review_id": review["id"], "decision_id": decision["id"]},
                            ensure_ascii=False,
                        ),
                    ),
                )
            return record, created

    def experiment_plans(self, proposal_id: str) -> list[dict[str, Any]]:
        with self.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM experiment_plans WHERE proposal_id = ? ORDER BY id DESC",
                (proposal_id,),
            ).fetchall()
        records = []
        for row in rows:
            record = dict(row)
            record["plan"] = json.loads(record.pop("plan_json"))
            records.append(record)
        return records

    def start_workflow(self, proposal_id: str) -> tuple[dict[str, Any], bool]:
        """Open the persistent workflow for a proposal (idempotent)."""
        with self.connection() as connection:
            if connection.execute(
                "SELECT 1 FROM proposals WHERE proposal_id = ?", (proposal_id,)
            ).fetchone() is None:
                raise ValueError("proposal not found")
            existing = connection.execute(
                "SELECT workflow_id FROM workflows WHERE proposal_id = ?", (proposal_id,)
            ).fetchone()
            created = existing is None
            if created:
                connection.execute(
                    "INSERT INTO workflows (workflow_id, proposal_id, created_at) VALUES (?, ?, ?)",
                    (str(uuid.uuid4()), proposal_id, utc_now()),
                )
        return self.get_workflow(proposal_id), created

    def get_workflow(self, proposal_id: str) -> dict[str, Any] | None:
        with self.connection() as connection:
            return self._load_workflow(connection, proposal_id)

    @staticmethod
    def _load_workflow(connection: sqlite3.Connection, proposal_id: str) -> dict[str, Any] | None:
        row = connection.execute(
            "SELECT * FROM workflows WHERE proposal_id = ?", (proposal_id,)
        ).fetchone()
        if row is None:
            return None
        events = [
            dict(item)
            for item in connection.execute(
                "SELECT * FROM workflow_events WHERE workflow_id = ? ORDER BY sequence",
                (row["workflow_id"],),
            ).fetchall()
        ]
        flow = _flow_from_events(row["workflow_id"], events)
        record = dict(row)
        record.update(
            state=flow.state if flow.verify_history() else "corrupt",
            history_valid=flow.verify_history(),
            events=events,
        )
        return record

    def advance_workflow(
        self,
        proposal_id: str,
        target: str,
        *,
        actor: str,
        rationale: str,
        human_approval: bool = False,
        evidence_ref: str | None = None,
        evidence_exists: Callable[[str], bool] | None = None,
    ) -> dict[str, Any]:
        """Append one gated transition, checking the persisted records it depends on."""
        with self.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            record = self._load_workflow(connection, proposal_id)
            if record is None:
                raise ValueError("workflow not started for this proposal")
            if not record["history_valid"]:
                raise ValueError("workflow history failed integrity verification")
            fingerprint = connection.execute(
                "SELECT fingerprint FROM proposals WHERE proposal_id = ?", (proposal_id,)
            ).fetchone()["fingerprint"]
            review = connection.execute(
                "SELECT id FROM proposal_reviews WHERE proposal_id = ? AND proposal_fingerprint = ? ORDER BY id DESC LIMIT 1",
                (proposal_id, fingerprint),
            ).fetchone()
            decision = connection.execute(
                "SELECT id, review_id, decision FROM proposal_decisions WHERE proposal_id = ? AND proposal_fingerprint = ? ORDER BY id DESC LIMIT 1",
                (proposal_id, fingerprint),
            ).fetchone()
            plan = connection.execute(
                "SELECT id, decision_id FROM experiment_plans WHERE proposal_id = ? AND proposal_fingerprint = ? ORDER BY id DESC LIMIT 1",
                (proposal_id, fingerprint),
            ).fetchone()
            review_id = decision_id = plan_id = None
            if target == "reviewed":
                if review is None:
                    raise ValueError("a persisted review is required before 'reviewed'")
                review_id = review["id"]
            elif target in {"accepted", "rejected"}:
                wanted = "accept" if target == "accepted" else "reject"
                if decision is None or decision["decision"] != wanted:
                    raise ValueError(f"the latest human decision must be '{wanted}'")
                if review is None or decision["review_id"] != review["id"]:
                    raise ValueError("the decision must reference the latest review")
                review_id, decision_id = review["id"], decision["id"]
            elif target in {"planned", "approved"}:
                if plan is None or decision is None or plan["decision_id"] != decision["id"]:
                    raise ValueError("a plan tied to the latest accept decision is required")
                if decision["decision"] != "accept":
                    raise ValueError("the latest human decision must be 'accept'")
                decision_id, plan_id = decision["id"], plan["id"]
            elif target == "completed":
                if not isinstance(evidence_ref, str) or not evidence_ref.strip():
                    raise ValueError("completion requires an evidence_ref")
                if evidence_exists is None or not evidence_exists(evidence_ref.strip()):
                    raise ValueError("evidence_ref was not found in the evidence ledger")
                evidence_ref = evidence_ref.strip()
            flow = _flow_from_events(record["workflow_id"], record["events"]).transition(
                target, actor=actor, rationale=rationale,
                human_approval=human_approval, evidence_ref=evidence_ref,
            )
            event = flow.events[-1]
            connection.execute(
                """
                INSERT INTO workflow_events
                    (workflow_id, sequence, previous_hash, event_hash, from_state, to_state,
                     actor, rationale, evidence_ref, review_id, decision_id, plan_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (record["workflow_id"], event.sequence, event.previous_hash, event.event_hash,
                 event.from_state, event.to_state, event.actor, event.rationale,
                 event.evidence_ref, review_id, decision_id, plan_id, utc_now()),
            )
            return self._load_workflow(connection, proposal_id)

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
                    json.dumps(baseline, ensure_ascii=False, allow_nan=False),
                    json.dumps(candidate, ensure_ascii=False, allow_nan=False),
                    json.dumps(metrics, ensure_ascii=False, allow_nan=False),
                    int(accepted),
                    utc_now(),
                ),
            )
            return int(cursor.lastrowid)

    def complete_experiment_cycle(
        self,
        cycle_id: int,
        *,
        name: str,
        baseline: dict[str, Any],
        candidate: dict[str, Any],
        metrics: dict[str, Any],
        accepted: bool,
        baseline_score: float,
        candidate_score: float,
        summary: str,
        setting_key: str | None = None,
        setting_value: Any = None,
    ) -> int:
        """Commit the experiment, optional setting, cycle, and event atomically."""
        encoded_baseline = json.dumps(
            baseline, ensure_ascii=False, allow_nan=False
        )
        encoded_candidate = json.dumps(
            candidate, ensure_ascii=False, allow_nan=False
        )
        encoded_metrics = json.dumps(
            metrics, ensure_ascii=False, allow_nan=False
        )
        encoded_setting = (
            json.dumps(setting_value, ensure_ascii=False, allow_nan=False)
            if accepted and setting_key is not None
            else None
        )
        with self.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO experiments
                    (cycle_id, name, baseline_json, candidate_json,
                     metrics_json, accepted, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cycle_id, name, encoded_baseline, encoded_candidate,
                    encoded_metrics, int(accepted), utc_now(),
                ),
            )
            if encoded_setting is not None and setting_key is not None:
                connection.execute(
                    """
                    INSERT INTO settings (key, value_json, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value_json = excluded.value_json,
                        updated_at = excluded.updated_at
                    """,
                    (setting_key, encoded_setting, utc_now()),
                )
            finished = connection.execute(
                """
                UPDATE cycles
                SET finished_at = ?, status = 'completed',
                    baseline_score = ?, candidate_score = ?,
                    accepted = ?, summary = ?
                WHERE id = ? AND status = 'running'
                """,
                (
                    utc_now(), baseline_score, candidate_score,
                    int(accepted), summary, cycle_id,
                ),
            )
            if finished.rowcount != 1:
                raise ValueError(f"cycle {cycle_id} is missing or no longer running")
            connection.execute(
                """
                INSERT INTO events
                    (occurred_at, level, event_type, message, details_json)
                VALUES (?, 'INFO', 'cycle_completed', ?, ?)
                """,
                (
                    utc_now(),
                    summary,
                    json.dumps(
                        {
                            "cycle_id": cycle_id,
                            "accepted": accepted,
                            "experiment_id": int(cursor.lastrowid),
                        },
                        ensure_ascii=False,
                    ),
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
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False)
        with self.connection() as connection:
            connection.execute(
                """
                INSERT INTO settings (key, value_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value_json = excluded.value_json,
                    updated_at = excluded.updated_at
                """,
                (key, encoded, utc_now()),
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
            proposals = connection.execute(
                "SELECT COUNT(*) AS total FROM proposals"
            ).fetchone()
            events = connection.execute(
                "SELECT COUNT(*) AS total FROM events"
            ).fetchone()
            reviews = connection.execute(
                "SELECT COUNT(*) AS total FROM proposal_reviews"
            ).fetchone()
            decisions = connection.execute(
                "SELECT COUNT(*) AS total FROM proposal_decisions"
            ).fetchone()
            plans = connection.execute(
                "SELECT COUNT(*) AS total FROM experiment_plans"
            ).fetchone()
            workflows = connection.execute(
                "SELECT COUNT(*) AS total FROM workflows"
            ).fetchone()
        return {
            "cycles": int(cycles["total"] or 0),
            "accepted_cycles": int(cycles["accepted"] or 0),
            "failed_cycles": int(cycles["failed"] or 0),
            "interrupted_cycles": int(cycles["interrupted"] or 0),
            "experiments": int(experiments["total"] or 0),
            "proposals": int(proposals["total"] or 0),
            "proposal_reviews": int(reviews["total"] or 0),
            "proposal_decisions": int(decisions["total"] or 0),
            "experiment_plans": int(plans["total"] or 0),
            "workflows": int(workflows["total"] or 0),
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


def _flow_from_events(workflow_id: str, events: list[dict[str, Any]]) -> Workflow:
    items = tuple(
        WorkflowEvent(
            sequence=e["sequence"], previous_hash=e["previous_hash"], event_hash=e["event_hash"],
            from_state=e["from_state"], to_state=e["to_state"], actor=e["actor"],
            rationale=e["rationale"], evidence_ref=e["evidence_ref"],
        )
        for e in events
    )
    return Workflow(workflow_id=workflow_id, state=items[-1].to_state if items else "received", events=items)
