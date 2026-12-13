"""Controlled optimization cycle orchestration."""

from __future__ import annotations

from typing import Any

from .benchmark import DEFAULT_POLICY, RetryPolicy, optimize_policy
from .db import Store

ACTIVE_POLICY_KEY = "active_retry_policy"
MINIMUM_IMPROVEMENT = 0.0001


def run_optimization_cycle(store: Store) -> dict[str, Any]:
    """Run one cycle exclusively; reject overlapping runs and recovery."""
    with store.exclusive_operation():
        return _run_optimization_cycle_locked(store)


def _run_optimization_cycle_locked(store: Store) -> dict[str, Any]:
    """Run one bounded experiment and persist its result atomically.

    The engine changes only a validated JSON policy setting. It never edits
    Python source files or executes candidate-generated code. The experiment,
    active setting, cycle completion, and audit event commit as one transaction.
    """
    cycle_id = store.start_cycle()
    baseline_score: float | None = None
    candidate_score: float | None = None

    try:
        saved_policy = store.get_setting(ACTIVE_POLICY_KEY, None)
        baseline = (
            DEFAULT_POLICY if saved_policy is None
            else RetryPolicy.from_dict(saved_policy)
        )

        result = optimize_policy(baseline)
        baseline_score = result.baseline_metrics.score
        candidate_score = result.candidate_metrics.score
        accepted = result.validation_improvement > MINIMUM_IMPROVEMENT

        metrics = {
            "baseline": result.baseline_metrics.to_dict(),
            "candidate": result.candidate_metrics.to_dict(),
            "optimization_improvement": round(result.improvement, 6),
            "validation_baseline": result.baseline_validation_metrics.to_dict(),
            "validation_candidate": result.candidate_validation_metrics.to_dict(),
            "validation_improvement": round(result.validation_improvement, 6),
            "evaluated_candidates": result.evaluated_candidates,
            "benchmark": "synthetic_retry_workload_v2_holdout",
        }
        summary = (
            f"Candidate improved the held-out score by {result.validation_improvement:.6f} points."
            if accepted
            else "No candidate improved the held-out score enough; no change was made."
        )

        store.complete_experiment_cycle(
            cycle_id,
            name="retry_policy_grid_search",
            baseline=result.baseline.to_dict(),
            candidate=result.candidate.to_dict(),
            metrics=metrics,
            accepted=accepted,
            baseline_score=baseline_score,
            candidate_score=candidate_score,
            summary=summary,
            setting_key=ACTIVE_POLICY_KEY if accepted else None,
            setting_value=result.candidate.to_dict() if accepted else None,
        )

        return {
            "cycle_id": cycle_id,
            "accepted": accepted,
            "baseline": result.baseline.to_dict(),
            "candidate": result.candidate.to_dict(),
            "baseline_metrics": result.baseline_metrics.to_dict(),
            "candidate_metrics": result.candidate_metrics.to_dict(),
            "validation_baseline_metrics": result.baseline_validation_metrics.to_dict(),
            "validation_candidate_metrics": result.candidate_validation_metrics.to_dict(),
            "improvement": round(result.improvement, 6),
            "validation_improvement": round(result.validation_improvement, 6),
            "evaluated_candidates": result.evaluated_candidates,
            "summary": summary,
        }
    except Exception as exc:
        store.finish_cycle(
            cycle_id,
            status="failed",
            baseline_score=baseline_score,
            candidate_score=candidate_score,
            accepted=False,
            summary=f"Cycle failed: {type(exc).__name__}: {exc}",
        )
        store.log_event(
            "ERROR",
            "cycle_failed",
            f"Cycle {cycle_id} failed.",
            {"error_type": type(exc).__name__, "error": str(exc)},
        )
        raise
