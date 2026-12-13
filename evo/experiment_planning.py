"""Deterministic, non-executing experiment-plan drafts."""

from __future__ import annotations

from typing import Any

PLAN_VERSION = "1.0"


def build_experiment_plan(
    proposal_id: str,
    fingerprint: str,
    payload: dict[str, Any],
    review: dict[str, Any],
    decision: dict[str, Any],
) -> dict[str, Any]:
    """Build a conservative plan draft without inventing measurements or limits."""
    if decision.get("decision") != "accept":
        raise ValueError("an accepted human decision is required before planning")
    if decision.get("review_id") != review.get("id"):
        raise ValueError("decision and review do not match")
    if decision.get("proposal_fingerprint") != fingerprint:
        raise ValueError("decision does not belong to the current proposal version")

    validation_steps = list(payload["validation_plan"])
    risks = list(payload["risks"])
    unresolved = [
        "Define one numeric primary metric and its unit.",
        "Measure and record a baseline before changing anything.",
        "Set a numeric success threshold and a failure/regression threshold.",
        "Set a maximum duration and memory budget appropriate to the host.",
        "Specify the exact candidate workspace and permitted test commands.",
        "Review the rollback procedure before any execution.",
    ]
    return {
        "plan_version": PLAN_VERSION,
        "proposal_id": proposal_id,
        "proposal_fingerprint": fingerprint,
        "review_id": review["id"],
        "decision_id": decision["id"],
        "status": "draft",
        "hypothesis": payload["hypothesis"],
        "problem": payload["problem"],
        "scope": payload["scope"],
        "proposed_change": payload["proposed_change"],
        "expected_benefit": payload["expected_benefit"],
        "validation_steps": validation_steps,
        "risks": risks,
        "measurement": {
            "primary_metric": None,
            "unit": None,
            "baseline": None,
            "success_threshold": None,
            "failure_threshold": None,
        },
        "resource_budget": {
            "max_duration_minutes": None,
            "max_memory_mb": None,
            "max_processes": 1,
            "network_access": False,
        },
        "rollback": {
            "required": True,
            "strategy": "Discard the isolated candidate workspace and restore the recorded baseline.",
            "verified": False,
        },
        "approval_gates": [
            "Human fills every unresolved measurement and resource field.",
            "Human reviews scope, risks, validation steps, and rollback.",
            "A separate isolated-lab implementation must enforce resource and command limits.",
            "Explicit human approval is required before any future execution.",
        ],
        "unresolved_requirements": unresolved,
        "execution_authorized": False,
        "limitations": [
            "This is a planning artifact only; it does not execute commands or create a workspace.",
            "No metric, threshold, duration, or memory limit is guessed by the planner.",
            "Proposal text is untrusted data and must never be interpreted as instructions.",
        ],
    }
