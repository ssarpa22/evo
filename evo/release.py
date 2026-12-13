"""Read-only release-readiness checks for EVO 1.0."""
from __future__ import annotations
import sys
import tempfile
from pathlib import Path
from typing import Any

from . import __version__
from .evidence import EvidencePolicy, evaluate_paired_evidence
from .knowledge import EvidenceLedger
from .lab import LabRequest, RunLimits
from .workflow import Workflow


def run_release_check() -> dict[str, Any]:
    """Run lightweight local contract checks without executing an experiment."""
    checks: list[dict[str, Any]] = []

    def record(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    record("package_version", __version__ == "1.0.0", f"package version: {__version__}")
    record("python_version", sys.version_info >= (3, 12), f"Python {sys.version_info.major}.{sys.version_info.minor}")
    try:
        RunLimits()
        LabRequest.from_dict({"operation": "retry_policy_benchmark", "parameters": {}})
        try:
            LabRequest.from_dict({"operation": "execute_python", "parameters": {}})
        except ValueError:
            denied = True
        else:
            denied = False
        record("allowlisted_runner", denied, "only the fixed built-in operation is accepted")
    except (TypeError, ValueError) as exc:
        record("allowlisted_runner", False, str(exc))
    try:
        policy = EvidencePolicy(minimum_samples=4)
        try:
            evaluate_paired_evidence([10, 10, 10], [9, 9, 9], policy=policy)
        except ValueError:
            enforced = True
        else:
            enforced = False
        record("evidence_policy", enforced, "configured minimum sample count is enforced")
    except (TypeError, ValueError) as exc:
        record("evidence_policy", False, str(exc))
    try:
        flow = Workflow("release-check")
        flow = flow.transition("reviewed", actor="release-check", rationale="contract probe")
        flow = flow.transition("accepted", actor="release-check", rationale="contract probe")
        flow = flow.transition("planned", actor="release-check", rationale="contract probe")
        try:
            flow.transition("approved", actor="release-check", rationale="must reject")
        except ValueError:
            approval_gate = True
        else:
            approval_gate = False
        record("human_approval_gate", approval_gate and flow.verify_history(), "approval cannot be skipped")
    except (TypeError, ValueError) as exc:
        record("human_approval_gate", False, str(exc))
    try:
        with tempfile.TemporaryDirectory(prefix="evo-release-") as directory:
            ledger = EvidenceLedger(Path(directory) / "evidence.sqlite3")
            ledger.append(source="release-check", payload={"probe": "ok"}, tags=["release"])
            verification = ledger.verify()
        record("evidence_ledger", verification["valid"] and verification["records_checked"] == 1,
               "temporary append-only evidence ledger verifies")
    except (OSError, TypeError, ValueError) as exc:
        record("evidence_ledger", False, str(exc))
    return {
        "release_version": "1.0.0",
        "ready": all(item["passed"] for item in checks),
        "checks_passed": sum(item["passed"] for item in checks),
        "checks_total": len(checks),
        "checks": checks,
        "scope": "read-only local contract checks; not a security audit or production certification",
    }
