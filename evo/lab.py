"""Allowlisted, in-process experiment runner (not an OS sandbox).

Only built-in operations can be dispatched. Proposal text is never imported,
evaluated, interpreted as a command, or treated as executable code.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from time import monotonic
from typing import Any

from .benchmark import DEFAULT_POLICY, optimize_policy

MAX_REQUEST_BYTES = 16 * 1024
SUPPORTED_OPERATION = "retry_policy_benchmark"


@dataclass(frozen=True)
class RunLimits:
    max_invocations: int = 1
    max_elapsed_seconds: float = 30.0
    max_memory_mb: int = 256
    network_access: bool = False
    subprocess_access: bool = False
    filesystem_write: bool = False

    def __post_init__(self) -> None:
        if isinstance(self.max_invocations, bool) or not 1 <= self.max_invocations <= 1:
            raise ValueError("max_invocations must be exactly 1 in EVO 0.6")
        if isinstance(self.max_elapsed_seconds, bool) or not 0 < self.max_elapsed_seconds <= 30:
            raise ValueError("max_elapsed_seconds must be in (0, 30]")
        if isinstance(self.max_memory_mb, bool) or not 16 <= self.max_memory_mb <= 1024:
            raise ValueError("max_memory_mb must be between 16 and 1024")
        if self.network_access or self.subprocess_access or self.filesystem_write:
            raise ValueError("network, subprocess, and filesystem writes are disabled")


@dataclass(frozen=True)
class LabRequest:
    operation: str
    parameters: dict[str, Any]

    @classmethod
    def from_dict(cls, value: Any) -> "LabRequest":
        if not isinstance(value, dict) or set(value) != {"operation", "parameters"}:
            raise ValueError("request must contain exactly operation and parameters")
        operation = value["operation"]
        parameters = value["parameters"]
        if operation != SUPPORTED_OPERATION:
            raise ValueError("operation is not in the built-in allowlist")
        if not isinstance(parameters, dict) or parameters:
            raise ValueError("retry_policy_benchmark accepts no caller parameters")
        try:
            encoded = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ValueError("request must be finite JSON data") from exc
        if len(encoded) > MAX_REQUEST_BYTES:
            raise ValueError("request exceeds the 16 KiB limit")
        return cls(operation=operation, parameters={})


def run_registered_experiment(request: LabRequest, limits: RunLimits | None = None) -> dict[str, Any]:
    """Run one fixed benchmark operation and return an auditable result.

    Elapsed time is checked after the operation returns; this is not a hard
    timeout and this process is not isolated from the host OS.
    """
    active_limits = limits or RunLimits()
    if not isinstance(request, LabRequest) or request.operation != SUPPORTED_OPERATION:
        raise ValueError("request is not an approved LabRequest")
    started = monotonic()
    result = optimize_policy(DEFAULT_POLICY)
    elapsed = monotonic() - started
    if elapsed > active_limits.max_elapsed_seconds:
        raise TimeoutError("registered operation exceeded its elapsed-time budget")
    return {
        "runner_version": "0.6",
        "operation": request.operation,
        "status": "completed",
        "elapsed_seconds": round(elapsed, 6),
        "limits": {
            "max_invocations": active_limits.max_invocations,
            "max_elapsed_seconds": active_limits.max_elapsed_seconds,
            "max_memory_mb": active_limits.max_memory_mb,
            "network_access": False,
            "subprocess_access": False,
            "filesystem_write": False,
        },
        "result": {
            "baseline": result.baseline.to_dict(),
            "candidate": result.candidate.to_dict(),
            "baseline_score": result.baseline_validation_metrics.score,
            "candidate_score": result.candidate_validation_metrics.score,
            "evaluated_candidates": result.evaluated_candidates,
        },
        "execution_boundary": "fixed in-process Python operation; not a security sandbox",
    }



def compare_repository_snapshots(
    baseline_root: str,
    candidate_root: str,
    home: str,
) -> dict[str, Any]:
    """Compare static scanner evidence for two repository snapshots.

    This is a deterministic static comparison, not a behavioral test. Incomplete
    scans are rejected so a smaller candidate inventory cannot look like an
    improvement merely because files were skipped.
    """
    import os
    from pathlib import Path

    from .repository_scan import IGNORED_DIRS, scan_repository

    baseline_path = Path(baseline_root).expanduser().resolve()
    candidate_path = Path(candidate_root).expanduser().resolve()
    if not baseline_path.is_dir() or not candidate_path.is_dir():
        raise ValueError("baseline and candidate must be existing directories")
    if baseline_path == candidate_path:
        raise ValueError("baseline and candidate must be different directories")
    if baseline_path in candidate_path.parents or candidate_path in baseline_path.parents:
        raise ValueError("baseline and candidate directories must not contain one another")
    data_home = Path(home).expanduser().resolve()
    for source_root in (baseline_path, candidate_path):
        try:
            data_home.relative_to(source_root)
        except ValueError:
            continue
        raise ValueError("EVO data home must be outside both input repositories")

    def python_paths(root: Path) -> set[str]:
        paths: set[str] = set()
        for current, directories, filenames in os.walk(root, followlinks=False):
            current_path = Path(current)
            directories[:] = sorted(
                name for name in directories
                if name not in IGNORED_DIRS and not (current_path / name).is_symlink()
            )
            for filename in filenames:
                path = current_path / filename
                if path.suffix.lower() == ".py" and not path.is_symlink():
                    paths.add(path.relative_to(root).as_posix())
        return paths

    baseline_paths = python_paths(baseline_path)
    candidate_paths = python_paths(candidate_path)
    added_paths = sorted(candidate_paths - baseline_paths)
    removed_paths = sorted(baseline_paths - candidate_paths)
    same_python_inventory = not added_paths and not removed_paths

    baseline = scan_repository(baseline_path)
    candidate = scan_repository(candidate_path)
    for label, report in (("baseline", baseline), ("candidate", candidate)):
        if report["inventory"]["files_skipped"]:
            raise ValueError(
                f"{label} scan was incomplete; skipped "
                f"{report['inventory']['files_skipped']} file(s)"
            )

    def indexed(report: dict[str, Any]) -> dict[tuple[str, str, int, str], dict[str, Any]]:
        return {
            (item["rule_id"], item["path"], item["line"], item["evidence_sha256"]): item
            for item in report["findings"]
        }

    before = indexed(baseline)
    after = indexed(candidate)
    removed_keys = sorted(set(before) - set(after))
    added_keys = sorted(set(after) - set(before))

    def public_finding(key: tuple[str, str, int, str], source: dict[str, Any]) -> dict[str, Any]:
        return {
            "rule_id": key[0],
            "path": key[1],
            "line": key[2],
            "severity": source["severity"],
            "message": source["message"],
            "evidence": source["evidence"],
        }

    def severity_count(report: dict[str, Any], severity: str) -> int:
        return sum(1 for item in report["findings"] if item["severity"] == severity)

    baseline_blocking = severity_count(baseline, "error") + severity_count(baseline, "warning")
    candidate_blocking = severity_count(candidate, "error") + severity_count(candidate, "warning")
    new_blocking = sum(1 for key in added_keys if after[key]["severity"] in {"error", "warning"})
    removed_blocking = sum(1 for key in removed_keys if before[key]["severity"] in {"error", "warning"})
    report: dict[str, Any] = {
        "schema_version": "1.0",
        "comparison_type": "static_repository_evidence",
        "status": "completed",
        "inputs": {
            "baseline": {
                "path": str(baseline_path),
                "fingerprint": baseline["repository_fingerprint"],
                "inventory": baseline["inventory"],
                "finding_count": baseline["finding_count"],
                "findings_by_rule": baseline["findings_by_rule"],
                "error_count": severity_count(baseline, "error"),
                "warning_count": severity_count(baseline, "warning"),
            },
            "candidate": {
                "path": str(candidate_path),
                "fingerprint": candidate["repository_fingerprint"],
                "inventory": candidate["inventory"],
                "finding_count": candidate["finding_count"],
                "findings_by_rule": candidate["findings_by_rule"],
                "error_count": severity_count(candidate, "error"),
                "warning_count": severity_count(candidate, "warning"),
            },
        },
        "delta": {
            "findings_removed": len(removed_keys),
            "findings_added": len(added_keys),
            "blocking_findings_removed": removed_blocking,
            "blocking_findings_added": new_blocking,
            "blocking_findings_change": candidate_blocking - baseline_blocking,
            "python_files_added": added_paths,
            "python_files_removed": removed_paths,
            "removed": [public_finding(key, before[key]) for key in removed_keys],
            "added": [public_finding(key, after[key]) for key in added_keys],
        },
        "assessment": {
            "static_signals_reduced": candidate_blocking < baseline_blocking,
            "no_new_blocking_signals": new_blocking == 0,
            "same_python_file_inventory": same_python_inventory,
            "static_candidate_looks_better": (
                same_python_inventory and candidate_blocking < baseline_blocking and new_blocking == 0
            ),
            "behavioral_improvement_proven": False,
            "requires_behavioral_validation": True,
        },
        "limitations": [
            "Static scanner signals are heuristics, not verified defects.",
            "Removing a finding does not prove behavior is preserved or software is better.",
            "No tests, benchmarks, or repository code were executed.",
            "Only Python files covered by the current scanner were compared.",
        ],
        "safety": {
            "input_repositories_modified": False,
            "executes_repository_code": False,
            "uses_network": False,
            "writes_into_input_repositories": False,
            "scan_complete": True,
        },
    }
    import uuid
    from datetime import datetime, timezone

    report["run_id"] = str(uuid.uuid4())
    report["created_at"] = datetime.now(timezone.utc).isoformat()
    reports_home = data_home / "lab-runs"
    reports_home.mkdir(parents=True, exist_ok=True)
    report_path = reports_home / f"{report['run_id']}-static-comparison.json"
    temporary_path = report_path.with_suffix(".json.tmp")
    report["report_file"] = str(report_path)
    temporary_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(report_path)
    return report
