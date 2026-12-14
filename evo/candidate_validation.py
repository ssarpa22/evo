"""Explicitly approved, bounded unittest execution in a candidate copy.

This is process containment, not an OS sandbox. Candidate tests execute with the
user's OS permissions and may access network, subprocesses, and host files.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from typing import Any

MAX_TIMEOUT_SECONDS = 120.0
MAX_OUTPUT_BYTES = 1_000_000


def _environment() -> dict[str, str]:
    allowed = (
        "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL",
        "LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH",
    )
    result = {key: os.environ[key] for key in allowed if key in os.environ}
    result.update({
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
    })
    return result


def validate_candidate_tests(
    workspace_manifest: str,
    home: str,
    *,
    approved: bool = False,
    timeout_seconds: float = 60.0,
) -> dict[str, Any]:
    if approved is not True:
        raise ValueError("candidate test execution requires explicit --approve-execution")
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
        raise ValueError("timeout_seconds must be a finite number")
    if not 1 <= timeout_seconds <= MAX_TIMEOUT_SECONDS:
        raise ValueError(f"timeout_seconds must be between 1 and {MAX_TIMEOUT_SECONDS}")

    manifest_path = Path(workspace_manifest).expanduser().resolve()
    data_home = Path(home).expanduser().resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("schema_version") != "1.0":
        raise ValueError("invalid workspace manifest")
    workspace = manifest.get("workspace")
    source = manifest.get("source")
    if not isinstance(workspace, dict) or not isinstance(source, dict):
        raise ValueError("workspace manifest is missing source or workspace paths")
    baseline_raw = workspace.get("baseline")
    candidate_raw = workspace.get("candidate")
    source_raw = source.get("path")
    if not all(isinstance(value, str) and value.strip() for value in (baseline_raw, candidate_raw, source_raw)):
        raise ValueError("workspace manifest paths must be non-empty strings")
    baseline = Path(baseline_raw).expanduser().resolve()
    candidate = Path(candidate_raw).expanduser().resolve()
    source_root = Path(source_raw).expanduser().resolve()
    if not baseline.is_dir() or not candidate.is_dir() or baseline == candidate:
        raise ValueError("baseline and candidate must be separate existing directories")
    if candidate.parent != baseline.parent:
        raise ValueError("baseline and candidate must be sibling workspace directories")
    if (source_root in (candidate, baseline) or source_root in candidate.parents
            or candidate in source_root.parents or baseline in source_root.parents):
        raise ValueError("source repository must remain separate from candidate")
    for protected in (source_root, baseline, candidate):
        if data_home == protected or protected in data_home.parents:
            raise ValueError("EVO data home must be outside source and workspace directories")
    tests_dir = candidate / "tests"
    if tests_dir.is_symlink() or not tests_dir.is_dir():
        raise ValueError("candidate must contain a regular tests directory")
    test_files = sorted(tests_dir.glob("test*.py"))
    if not test_files or any(path.is_symlink() for path in test_files):
        raise ValueError("candidate tests directory must contain regular test*.py files")

    command = [
        sys.executable, "-I", "-m", "unittest", "discover",
        "-s", "tests", "-t", ".", "-v",
    ]
    run_id = str(uuid.uuid4())
    started = time.monotonic()
    status = "failed"
    return_code: int | None = None
    stdout_text = ""
    stderr_text = ""
    termination_reason: str | None = None
    reports_home = data_home / "lab-runs"
    reports_home.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryFile() as stdout_file, tempfile.TemporaryFile() as stderr_file:
        creation_flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
        try:
            process = subprocess.Popen(
                command,
                cwd=candidate,
                env=_environment(),
                stdin=subprocess.DEVNULL,
                stdout=stdout_file,
                stderr=stderr_file,
                shell=False,
                close_fds=True,
                creationflags=creation_flags,
                start_new_session=(os.name != "nt"),
            )
        except OSError as exc:
            raise RuntimeError(f"could not start candidate test runner: {exc}") from exc

        while process.poll() is None:
            elapsed = time.monotonic() - started
            stdout_file.flush()
            stderr_file.flush()
            if stdout_file.tell() + stderr_file.tell() > MAX_OUTPUT_BYTES:
                termination_reason = "output_limit_exceeded"
                process.kill()
                break
            if elapsed > timeout_seconds:
                termination_reason = "timeout"
                process.kill()
                break
            time.sleep(0.05)
        try:
            return_code = process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            return_code = process.wait()
        stdout_file.flush()
        stderr_file.flush()
        if stdout_file.tell() + stderr_file.tell() > MAX_OUTPUT_BYTES and termination_reason is None:
            termination_reason = "output_limit_exceeded"
        stdout_file.seek(0)
        stderr_file.seek(0)
        stdout_text = stdout_file.read(MAX_OUTPUT_BYTES + 1).decode("utf-8", errors="replace")[-MAX_OUTPUT_BYTES:]
        stderr_text = stderr_file.read(MAX_OUTPUT_BYTES + 1).decode("utf-8", errors="replace")[-MAX_OUTPUT_BYTES:]

    elapsed = round(time.monotonic() - started, 6)
    if termination_reason is None:
        status = "passed" if return_code == 0 else "failed"
    else:
        status = termination_reason

    report = {
        "schema_version": "1.0",
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "command": command,
        "working_directory": str(candidate),
        "test_files_discovered": len(test_files),
        "return_code": return_code,
        "elapsed_seconds": elapsed,
        "timeout_seconds": float(timeout_seconds),
        "output_limit_bytes": MAX_OUTPUT_BYTES,
        "stdout": stdout_text,
        "stderr": stderr_text,
        "safety": {
            "explicit_human_execution_approval": True,
            "original_source_modified_by_evo": False,
            "baseline_modified_by_evo": False,
            "candidate_modified_by_evo": False,
            "repository_tests_were_executed": True,
            "network_access_blocked": False,
            "subprocess_access_blocked": False,
            "os_sandbox": False,
        },
        "execution_boundary": (
            "fixed unittest discovery command in a child process with a reduced environment "
            "and wall/output limits; NOT an OS sandbox. Tests run with the user's OS permissions."
        ),
    }
    report_path = reports_home / f"{run_id}-candidate-tests.json"
    temporary = report_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(report_path)
    report["report_file"] = str(report_path)
    return report



def validate_workspace_pair(
    workspace_manifest: str,
    home: str,
    *,
    approved: bool = False,
    timeout_seconds: float = 60.0,
) -> dict[str, Any]:
    """Run the same fixed unittest command against baseline and candidate.

    This is a paired pass/fail comparison, not proof of performance or quality
    improvement. Both runs execute repository-controlled tests with user rights.
    """
    if approved is not True:
        raise ValueError("paired test execution requires explicit --approve-execution")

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

    with tempfile.TemporaryDirectory(prefix="evo-paired-validation-") as temp_dir:
        pair_manifest = Path(temp_dir) / "workspace.json"
        pair_data = json.loads(json.dumps(manifest))
        pair_data["workspace"] = dict(workspace)
        pair_data["workspace"]["baseline"], pair_data["workspace"]["candidate"] = candidate, baseline
        pair_manifest.write_text(json.dumps(pair_data), encoding="utf-8")
        baseline_result = validate_candidate_tests(
            str(pair_manifest), home, approved=True, timeout_seconds=timeout_seconds
        )

        pair_data["workspace"]["baseline"], pair_data["workspace"]["candidate"] = baseline, candidate
        pair_manifest.write_text(json.dumps(pair_data), encoding="utf-8")
        candidate_result = validate_candidate_tests(
            str(pair_manifest), home, approved=True, timeout_seconds=timeout_seconds
        )

    baseline_status = baseline_result["status"]
    candidate_status = candidate_result["status"]
    if baseline_status == "passed" and candidate_status == "passed":
        assessment = "both_passed"
    elif baseline_status == "passed" and candidate_status == "failed":
        assessment = "candidate_regression"
    elif baseline_status == "failed" and candidate_status == "passed":
        assessment = "candidate_only_passes"
    elif baseline_status == "failed" and candidate_status == "failed":
        assessment = "both_failed"
    else:
        assessment = "inconclusive"

    run_id = str(uuid.uuid4())
    report = {
        "schema_version": "1.0",
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "assessment": assessment,
        "baseline": {
            "status": baseline_status,
            "return_code": baseline_result["return_code"],
            "elapsed_seconds": baseline_result["elapsed_seconds"],
            "report_file": baseline_result["report_file"],
        },
        "candidate": {
            "status": candidate_status,
            "return_code": candidate_result["return_code"],
            "elapsed_seconds": candidate_result["elapsed_seconds"],
            "report_file": candidate_result["report_file"],
        },
        "same_validation_protocol": True,
        "explicit_human_execution_approval": True,
        "interpretation": (
            "Pass/fail comparison only. Passing tests does not establish that a change "
            "is useful, correct, faster, or secure; inspect diffs and test coverage."
        ),
        "os_sandbox": False,
    }
    reports_home = Path(home).expanduser().resolve() / "lab-runs"
    reports_home.mkdir(parents=True, exist_ok=True)
    report_path = reports_home / f"{run_id}-paired-tests.json"
    temporary = report_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(report_path)
    report["report_file"] = str(report_path)
    return report
