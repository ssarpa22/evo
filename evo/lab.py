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
