"""Verifiable, read-only export of EVO's decision records."""
from __future__ import annotations

from hashlib import sha256
import json
from typing import Any

from . import __version__
from .db import Store, _flow_from_events

EXPORT_FORMAT = "evo-export/1"
TABLES = (
    "proposals", "proposal_reviews", "proposal_decisions", "experiment_plans",
    "workflows", "workflow_events",
)


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _digest(tables: dict[str, list[dict[str, Any]]]) -> str:
    return sha256(_canonical(tables).encode("utf-8")).hexdigest()


def export_store(store: Store) -> dict[str, Any]:
    """Snapshot the human-governance tables in one read transaction."""
    with store.connection() as connection:
        connection.execute("BEGIN")
        tables = {
            name: [dict(row) for row in connection.execute(f"SELECT * FROM {name} ORDER BY 1, 2").fetchall()]
            for name in TABLES
        }
    return {
        "format": EXPORT_FORMAT,
        "evo_version": __version__,
        "counts": {name: len(rows) for name, rows in tables.items()},
        "sha256": _digest(tables),
        "tables": tables,
    }


def verify_export(data: Any) -> dict[str, Any]:
    """Check structure, content digest, links, and every workflow hash chain."""
    problems: list[str] = []
    if not isinstance(data, dict) or data.get("format") != EXPORT_FORMAT:
        return {"valid": False, "problems": ["unsupported or missing export format"]}
    tables = data.get("tables")
    if not isinstance(tables, dict) or set(tables) != set(TABLES) or not all(
        isinstance(rows, list) and all(isinstance(r, dict) for r in rows) for rows in tables.values()
    ):
        return {"valid": False, "problems": ["tables are missing or malformed"]}
    if data.get("counts") != {name: len(rows) for name, rows in tables.items()}:
        problems.append("row counts do not match the manifest")
    try:
        if data.get("sha256") != _digest(tables):
            problems.append("content digest does not match the manifest")
    except (TypeError, ValueError):
        return {"valid": False, "problems": ["tables contain non-JSON data"]}

    proposals = {r.get("proposal_id") for r in tables["proposals"]}
    reviews = {r.get("id") for r in tables["proposal_reviews"]}
    decisions = {r.get("id") for r in tables["proposal_decisions"]}
    plans = {r.get("id") for r in tables["experiment_plans"]}
    for row in tables["proposal_reviews"] + tables["proposal_decisions"] + tables["experiment_plans"]:
        if row.get("proposal_id") not in proposals:
            problems.append(f"record {row.get('id')} references an unknown proposal")
    workflows = {r.get("workflow_id"): r.get("proposal_id") for r in tables["workflows"]}
    for workflow_id, proposal_id in workflows.items():
        if proposal_id not in proposals:
            problems.append(f"workflow {workflow_id} references an unknown proposal")
    by_flow: dict[str, list[dict[str, Any]]] = {}
    for event in tables["workflow_events"]:
        by_flow.setdefault(event.get("workflow_id"), []).append(event)
        for key, valid in (("review_id", reviews), ("decision_id", decisions), ("plan_id", plans)):
            if event.get(key) is not None and event[key] not in valid:
                problems.append(f"workflow event {event.get('event_hash')} has a dangling {key}")
    for workflow_id, events in by_flow.items():
        if workflow_id not in workflows:
            problems.append(f"events reference unknown workflow {workflow_id}")
            continue
        try:
            ordered = sorted(events, key=lambda e: e["sequence"])
            if not _flow_from_events(workflow_id, ordered).verify_history():
                problems.append(f"workflow {workflow_id} failed hash-chain verification")
        except (KeyError, TypeError):
            problems.append(f"workflow {workflow_id} has malformed events")
    return {"valid": not problems, "problems": problems, "counts": data.get("counts")}
