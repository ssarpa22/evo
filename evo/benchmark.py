"""Deterministic benchmark and bounded search for EVO's retry policy.

This is a deliberately narrow first optimization target. It proves the experiment
loop without allowing an LLM to modify or execute arbitrary source code.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Iterable


@dataclass(frozen=True)
class RetryPolicy:
    max_retries: int = 1
    base_delay_seconds: float = 0.05
    backoff_multiplier: float = 2.0

    def __post_init__(self) -> None:
        if isinstance(self.max_retries, bool) or not isinstance(self.max_retries, int):
            raise ValueError("max_retries must be an integer")
        if not 0 <= self.max_retries <= 8:
            raise ValueError("max_retries must be between 0 and 8")

        if (
            isinstance(self.base_delay_seconds, bool)
            or not isinstance(self.base_delay_seconds, (int, float))
            or not math.isfinite(self.base_delay_seconds)
        ):
            raise ValueError("base_delay_seconds must be a finite number")
        if not 0.001 <= self.base_delay_seconds <= 2.0:
            raise ValueError("base_delay_seconds must be between 0.001 and 2.0")

        if (
            isinstance(self.backoff_multiplier, bool)
            or not isinstance(self.backoff_multiplier, (int, float))
            or not math.isfinite(self.backoff_multiplier)
        ):
            raise ValueError("backoff_multiplier must be a finite number")
        if not 1.0 <= self.backoff_multiplier <= 5.0:
            raise ValueError("backoff_multiplier must be between 1.0 and 5.0")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "RetryPolicy":
        if not isinstance(value, dict):
            raise ValueError("retry policy must be a JSON object")
        required = {"max_retries", "base_delay_seconds", "backoff_multiplier"}
        if set(value) != required:
            raise ValueError("retry policy contains missing or unexpected fields")
        return cls(
            max_retries=value["max_retries"],
            base_delay_seconds=value["base_delay_seconds"],
            backoff_multiplier=value["backoff_multiplier"],
        )


@dataclass(frozen=True)
class Scenario:
    name: str
    failure_probability: float
    weight: float = 1.0


@dataclass(frozen=True)
class PolicyMetrics:
    score: float
    success_rate: float
    expected_attempts: float
    expected_wait_seconds: float

    def to_dict(self) -> dict[str, float]:
        return asdict(self)


@dataclass(frozen=True)
class OptimizationResult:
    baseline: RetryPolicy
    baseline_metrics: PolicyMetrics
    candidate: RetryPolicy
    candidate_metrics: PolicyMetrics
    evaluated_candidates: int

    @property
    def improvement(self) -> float:
        return self.candidate_metrics.score - self.baseline_metrics.score


DEFAULT_SCENARIOS: tuple[Scenario, ...] = (
    Scenario("healthy", 0.05, 1.0),
    Scenario("occasional_failure", 0.15, 1.0),
    Scenario("unstable", 0.35, 1.0),
    Scenario("high_failure", 0.65, 1.0),
)

DEFAULT_POLICY = RetryPolicy()


def evaluate_policy(
    policy: RetryPolicy,
    scenarios: Iterable[Scenario] = DEFAULT_SCENARIOS,
) -> PolicyMetrics:
    """Calculate expected outcomes over a deterministic synthetic workload.

    Score rewards successful completion and penalizes extra attempts and delay.
    This is a simulation metric, not a claim about production performance.
    """
    scenario_list = tuple(scenarios)
    if not scenario_list:
        raise ValueError("At least one benchmark scenario is required")
    if any(not 0.0 <= item.failure_probability <= 1.0 for item in scenario_list):
        raise ValueError("Failure probabilities must be between 0 and 1")
    if any(item.weight <= 0 for item in scenario_list):
        raise ValueError("Scenario weights must be positive")

    total_weight = sum(item.weight for item in scenario_list)
    success_total = 0.0
    attempts_total = 0.0
    wait_total = 0.0

    for scenario in scenario_list:
        probability = scenario.failure_probability
        retries = policy.max_retries

        success_probability = 1.0 - (probability ** (retries + 1))
        expected_attempts = sum(probability ** index for index in range(retries + 1))
        expected_wait = sum(
            (probability ** retry_index)
            * policy.base_delay_seconds
            * (policy.backoff_multiplier ** (retry_index - 1))
            for retry_index in range(1, retries + 1)
        )

        success_total += success_probability * scenario.weight
        attempts_total += expected_attempts * scenario.weight
        wait_total += expected_wait * scenario.weight

    success_rate = success_total / total_weight
    expected_attempts = attempts_total / total_weight
    expected_wait = wait_total / total_weight
    score = (
        100.0 * success_rate
        - 3.0 * (expected_attempts - 1.0)
        - 20.0 * expected_wait
    )

    return PolicyMetrics(
        score=round(score, 6),
        success_rate=round(success_rate, 6),
        expected_attempts=round(expected_attempts, 6),
        expected_wait_seconds=round(expected_wait, 6),
    )


def candidate_policies() -> list[RetryPolicy]:
    """Return a small, bounded and reproducible candidate search space."""
    return [
        RetryPolicy(retries, delay, multiplier)
        for retries in range(0, 6)
        for delay in (0.01, 0.025, 0.05, 0.1)
        for multiplier in (1.5, 2.0, 3.0)
    ]


def optimize_policy(
    baseline: RetryPolicy,
    scenarios: Iterable[Scenario] = DEFAULT_SCENARIOS,
) -> OptimizationResult:
    scenario_list = tuple(scenarios)
    baseline_metrics = evaluate_policy(baseline, scenario_list)
    candidates = candidate_policies()
    evaluated = [
        (policy, evaluate_policy(policy, scenario_list))
        for policy in candidates
    ]

    # Prefer fewer retries and less delay when scores tie.
    candidate, candidate_metrics = max(
        evaluated,
        key=lambda item: (
            item[1].score,
            -item[0].max_retries,
            -item[0].base_delay_seconds,
            -item[0].backoff_multiplier,
        ),
    )

    return OptimizationResult(
        baseline=baseline,
        baseline_metrics=baseline_metrics,
        candidate=candidate,
        candidate_metrics=candidate_metrics,
        evaluated_candidates=len(evaluated),
    )
