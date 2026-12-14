"""Deterministic prioritization of static repository findings.

Scores are triage hints, not defect probabilities. No source code is executed
or modified by this module.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .repository_scan import RepositoryScanError, scan_repository

_RULES = {
    "python-syntax-error": (35, "correctness", "Compile the affected module and add a focused regression test."),
    "dynamic-execution": (30, "security-review", "Trace inputs and prove whether untrusted data can reach the dynamic execution site."),
    "subprocess-shell": (30, "security-review", "Replace shell composition where possible and test argument handling with hostile input."),
    "broad-exception": (18, "reliability", "Identify expected exceptions and test that unexpected failures remain visible."),
    "mutable-default": (16, "correctness", "Add a regression test using two independent calls and verify state is not shared."),
    "long-function": (9, "maintainability", "Measure branch/statement complexity and isolate one behavior-preserving extraction."),
    "maintenance-marker": (5, "maintenance", "Confirm whether the marker is still actionable and link it to an issue or remove it."),
}


def prioritize_findings(report: dict[str, Any], *, limit: int = 20) -> dict[str, Any]:
    """Rank scanner findings into actionable review cards without claiming defects."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    findings = report.get("findings")
    if not isinstance(findings, list):
        raise ValueError("report must contain a findings list")

    cards = []
    seen: set[tuple[str, str, str]] = set()
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        rule_id = finding.get("rule_id")
        path = finding.get("path")
        line = finding.get("line")
        if not isinstance(rule_id, str) or not isinstance(path, str) or not isinstance(line, int):
            continue
        identity = (rule_id, path, str(line))
        if identity in seen:
            continue
        seen.add(identity)
        base, category, validation = _RULES.get(
            rule_id, (4, "review", "Inspect the evidence and define a reproducible test.")
        )
        severity = finding.get("severity")
        severity_bonus = {"error": 12, "warning": 7, "info": 0}.get(severity, 0)
        score = min(100, base + severity_bonus)
        level = "high" if score >= 35 else "medium" if score >= 18 else "low"
        cards.append({
            "priority_score": score,
            "priority": level,
            "category": category,
            "title": str(finding.get("message", rule_id))[:180],
            "evidence_ref": f"{Path(path).as_posix()}:{line}",
            "rule_id": rule_id,
            "evidence": str(finding.get("evidence", ""))[:240],
            "recommended_validation": validation,
            "status": "unverified-signal",
        })

    cards.sort(key=lambda item: (
        -item["priority_score"], item["evidence_ref"], item["rule_id"]
    ))
    selected = cards[:limit]
    return {
        "schema_version": "1.0",
        "repository_fingerprint": report.get("repository_fingerprint"),
        "opportunities": selected,
        "opportunity_count": len(cards),
        "returned_count": len(selected),
        "interpretation": (
            "Priority scores are deterministic triage heuristics, not probabilities "
            "or proof of defects. Verify each source claim and establish a baseline "
            "before changing code."
        ),
        "safety": {
            "read_only": True,
            "executes_repository_code": False,
            "writes_repository_files": False,
        },
    }


def scan_and_prioritize(root: str | Path, *, limit: int = 20) -> dict[str, Any]:
    """Run the bounded scanner and return ranked, evidence-linked opportunities."""
    return prioritize_findings(scan_repository(root), limit=limit)
