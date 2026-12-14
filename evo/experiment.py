"""Orchestrate a reviewed candidate patch through static and paired-test evaluation.

The orchestrator never changes the source repository or merges a candidate.
Patch application and test execution require separate explicit approvals.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .candidate_patch import apply_candidate_patch
from .candidate_validation import validate_workspace_pair
from .lab import compare_repository_snapshots


def run_candidate_experiment(
    workspace_manifest: str,
    patch_file: str,
    home: str,
    *,
    approve_patch: bool = False,
    approve_execution: bool = False,
    timeout_seconds: float = 60.0,
) -> dict[str, Any]:
    """Apply one reviewed patch to candidate, compare snapshots, and run paired tests."""
    if approve_patch is not True:
        raise ValueError("candidate modification requires explicit --approve-patch")
    if approve_execution is not True:
        raise ValueError("baseline/candidate test execution requires explicit --approve-execution")

    manifest_path = Path(workspace_manifest).expanduser().resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("schema_version") != "1.0":
        raise ValueError("invalid workspace manifest")
    workspace = manifest.get("workspace")
    if not isinstance(workspace, dict):
        raise ValueError("workspace manifest is missing workspace paths")
    baseline = workspace.get("baseline")
    candidate = workspace.get("candidate")
    if not isinstance(baseline, str) or not isinstance(candidate, str):
        raise ValueError("workspace manifest is missing baseline or candidate paths")

    patch_result = apply_candidate_patch(
        str(manifest_path), patch_file, home, approved=True
    )

    comparison = None
    comparison_error = None
    try:
        comparison = compare_repository_snapshots(baseline, candidate, home)
    except (OSError, ValueError, RuntimeError) as exc:
        comparison_error = f"{type(exc).__name__}: {exc}"

    paired = None
    paired_error = None
    try:
        paired = validate_workspace_pair(
            str(manifest_path), home, approved=True, timeout_seconds=timeout_seconds
        )
    except (OSError, ValueError, RuntimeError) as exc:
        paired_error = f"{type(exc).__name__}: {exc}"

    assessment = paired["assessment"] if paired is not None else "inconclusive"
    run_id = str(uuid.uuid4())
    report = {
        "schema_version": "1.0",
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "assessment": assessment,
        "candidate_disposition": "retained_for_human_review",
        "patch": patch_result,
        "static_comparison": comparison,
        "static_comparison_error": comparison_error,
        "paired_tests": paired,
        "paired_tests_error": paired_error,
        "approvals": {
            "candidate_patch": True,
            "baseline_and_candidate_test_execution": True,
        },
        "safety": {
            "original_source_modified": False,
            "baseline_modified_by_evo": False,
            "candidate_modified": True,
            "automatic_rollback": False,
            "merge_or_deploy": False,
            "os_sandbox": False,
        },
        "interpretation": (
            "This report combines static scanner signals and paired unittest pass/fail. "
            "It does not prove semantic correctness, usefulness, security, or performance. "
            "Review the patch, backup, logs, test coverage, and static comparison manually."
        ),
    }
    reports_home = Path(home).expanduser().resolve() / "lab-runs"
    reports_home.mkdir(parents=True, exist_ok=True)
    report_path = reports_home / f"{run_id}-experiment.json"
    temporary = report_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(report_path)
    report["report_file"] = str(report_path)
    return report
