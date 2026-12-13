"""Paired, deterministic experiment evidence summaries.

This module reports descriptive repeatability; it does not claim statistical
significance or generalization beyond the supplied measurements.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from statistics import median
from typing import Iterable


@dataclass(frozen=True)
class EvidencePolicy:
    minimum_samples: int = 3
    minimum_win_rate: float = 0.8
    minimum_median_improvement_percent: float = 1.0

    def __post_init__(self) -> None:
        if isinstance(self.minimum_samples, bool) or not 3 <= self.minimum_samples <= 100:
            raise ValueError("minimum_samples must be between 3 and 100")
        if isinstance(self.minimum_win_rate, bool) or not 0.5 < self.minimum_win_rate <= 1:
            raise ValueError("minimum_win_rate must be in (0.5, 1]")
        if isinstance(self.minimum_median_improvement_percent, bool) or not 0 <= self.minimum_median_improvement_percent <= 100:
            raise ValueError("minimum_median_improvement_percent must be between 0 and 100")


def _measurements(values: Iterable[float], label: str) -> tuple[float, ...]:
    try:
        result = tuple(values)
    except TypeError as exc:
        raise ValueError(f"{label} must be an iterable of finite numbers") from exc
    if not 3 <= len(result) <= 100:
        raise ValueError(f"{label} must contain between 3 and 100 samples")
    for value in result:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
            raise ValueError(f"{label} must contain only finite numeric values")
        if value <= 0:
            raise ValueError(f"{label} values must be greater than zero")
    return tuple(float(value) for value in result)


def evaluate_paired_evidence(
    baseline: Iterable[float],
    candidate: Iterable[float],
    *,
    direction: str = "lower",
    policy: EvidencePolicy | None = None,
) -> dict[str, object]:
    """Compare paired repeated measurements; each index is one matched run."""
    active = policy or EvidencePolicy()
    before = _measurements(baseline, "baseline")
    after = _measurements(candidate, "candidate")
    if len(before) != len(after):
        raise ValueError("baseline and candidate must have the same sample count")
    if direction not in {"lower", "higher"}:
        raise ValueError("direction must be 'lower' or 'higher'")

    improvements = tuple(
        ((old - new) if direction == "lower" else (new - old)) / old * 100
        for old, new in zip(before, after)
    )
    wins = sum(value > 0 for value in improvements)
    losses = sum(value < 0 for value in improvements)
    ties = len(improvements) - wins - losses
    median_improvement = median(improvements)
    win_rate = wins / len(improvements)
    accepted = (
        wins / len(improvements) >= active.minimum_win_rate
        and median_improvement >= active.minimum_median_improvement_percent
    )
    return {
        "evidence_version": "1.0",
        "sample_count": len(improvements),
        "direction": direction,
        "baseline_median": median(before),
        "candidate_median": median(after),
        "median_improvement_percent": round(median_improvement, 6),
        "wins": wins,
        "losses": losses,
        "ties": ties,
        "win_rate": round(win_rate, 6),
        "decision": "candidate_supported" if accepted else "insufficient_evidence",
        "policy": {
            "minimum_samples": active.minimum_samples,
            "minimum_win_rate": active.minimum_win_rate,
            "minimum_median_improvement_percent": active.minimum_median_improvement_percent,
        },
        "limitations": [
            "descriptive paired summary; no p-value or confidence interval",
            "result applies only to the supplied matched measurements",
            "measurement quality and independence are not verified",
        ],
    }
