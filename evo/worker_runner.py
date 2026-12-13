"""Bounded subprocess orchestration for EVO's fixed built-in experiment.

No proposal text becomes a command or source file. The child receives one
strict JSON request over stdin and runs only the existing allowlisted operation.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
from typing import Any

from .lab import LabRequest, MAX_REQUEST_BYTES

MAX_WORKER_TIMEOUT_SECONDS = 30.0
MAX_WORKER_OUTPUT_BYTES = 64 * 1024


class WorkerError(RuntimeError):
    """The bounded worker failed, timed out, or returned an invalid response."""


def _worker_environment() -> dict[str, str]:
    """Build a minimal environment; do not forward arbitrary parent secrets."""
    allowed = ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL", "LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH")
    environment = {key: os.environ[key] for key in allowed if key in os.environ}
    environment["PYTHONNOUSERSITE"] = "1"
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONIOENCODING"] = "utf-8"
    return environment


def run_in_worker(request: LabRequest, *, timeout_seconds: float = 30.0) -> dict[str, Any]:
    """Run the built-in operation in a child process with a hard wall timeout.

    The subprocess is launched without a shell, receives no arbitrary command,
    and gets a reduced environment. This is process isolation, not a security
    sandbox: this implementation does not disable networking or enforce a
    kernel memory/filesystem policy.
    """
    if not isinstance(request, LabRequest):
        raise TypeError("request must be a validated LabRequest")
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
        raise ValueError("timeout_seconds must be a finite number")
    if not math.isfinite(timeout_seconds) or not 0.1 <= timeout_seconds <= MAX_WORKER_TIMEOUT_SECONDS:
        raise ValueError(f"timeout_seconds must be between 0.1 and {MAX_WORKER_TIMEOUT_SECONDS}")

    payload = json.dumps(
        {"operation": request.operation, "parameters": request.parameters},
        ensure_ascii=False, allow_nan=False, separators=(",", ":"),
    )
    if len(payload.encode("utf-8")) > MAX_REQUEST_BYTES:
        raise ValueError("request exceeds the 16 KiB limit")

    package_root = Path(__file__).resolve().parent.parent
    command = [sys.executable, "-m", "evo.worker"]
    started = monotonic()
    try:
        completed = subprocess.run(
            command,
            input=payload,
            text=True,
            encoding="utf-8",
            errors="strict",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=package_root,
            env=_worker_environment(),
            shell=False,
            check=False,
            timeout=float(timeout_seconds),
        )
    except subprocess.TimeoutExpired as exc:
        raise WorkerError(f"worker exceeded {timeout_seconds:.3f}s wall-time limit") from exc
    except OSError as exc:
        raise WorkerError(f"could not start worker: {exc}") from exc

    elapsed = monotonic() - started
    output = completed.stdout
    if len(output.encode("utf-8")) > MAX_WORKER_OUTPUT_BYTES:
        raise WorkerError("worker output exceeded the 64 KiB limit")
    if completed.returncode != 0:
        detail = completed.stderr.strip()[-2000:] or output.strip()[-2000:] or "no diagnostic output"
        raise WorkerError(f"worker exited with code {completed.returncode}: {detail}")
    try:
        envelope = json.loads(output)
    except (json.JSONDecodeError, TypeError) as exc:
        raise WorkerError("worker returned invalid JSON") from exc
    if not isinstance(envelope, dict) or set(envelope) != {"ok", "result"} or envelope["ok"] is not True:
        raise WorkerError("worker returned an invalid response envelope")
    result = envelope["result"]
    if not isinstance(result, dict) or result.get("status") != "completed":
        raise WorkerError("worker result does not satisfy the completion contract")
    return {
        "status": "completed",
        "elapsed_seconds": round(elapsed, 6),
        "return_code": completed.returncode,
        "result": result,
        "execution_boundary": "fixed allowlisted child process; not an OS security sandbox",
    }
