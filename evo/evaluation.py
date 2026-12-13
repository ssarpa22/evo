"""Deterministic, explainable triage for stored proposals.

This is a lexical readiness heuristic, not semantic review. It never executes
proposal content, changes proposal status, or approves experiments.
"""
from __future__ import annotations

import re
from typing import Any

RUBRIC_VERSION = "1.1"

_WORD_RE = re.compile(r"[\w%.-]+", re.UNICODE)
_MEASURE_RE = re.compile(
    r"\b(\d+(?:[.,]\d+)?%?|ms|seconds?|minutes?|hours?|"
    r"count|counts|ratio|rate|latency|memory|cpu|errors?|"
    r"porcentaje|segundos?|minutos?|horas?|cantidad|tasa|"
    r"medir|métrica|metric|benchmark|before|after|antes|después)\b",
    re.IGNORECASE,
)
_CAUSAL_RE = re.compile(
    r"\b(because|by|through|so that|which|reduce|reduces|prevent|"
    r"prevents|enable|enables|allow|allows|mediante|porque|para que|"
    r"permite|permitir|reduce|reducir|evita|evitar|al)\b",
    re.IGNORECASE,
)
_ACTION_RE = re.compile(
    r"\b(add|remove|replace|validate|measure|compare|record|limit|"
    r"introduce|separate|cache|deduplicate|test|agregar|quitar|"
    r"reemplazar|validar|medir|comparar|registrar|limitar|"
    r"introducir|separar|probar|deduplicar)\b",
    re.IGNORECASE,
)
_OBSERVABLE_RE = re.compile(
    r"\b(test|tests|assert|verify|check|measure|compare|count|"
    r"benchmark|output|log|pass|fail|regression|testear|prueba|"
    r"probar|comprobar|verificar|medir|comparar|contar|resultado|"
    r"salida|registro|antes|después|único|un único)\b",
    re.IGNORECASE,
)
_UNSAFE_RE = re.compile(
    r"\b(eval|exec|shell|powershell|cmd\.exe|subprocess|"
    r"arbitrary code|arbitrary command|código arbitrario|comandos arbitrarios|"
    r"run arbitrary|execute arbitrary|execute code|execute command|run command|"
    r"run commands|ejecutar código|ejecutar comandos|código generado|"
    r"os\.system|popen|child_process|spawn|borrar todos|delete all|"
    r"drop database|delete database|borrar base de datos|format disk|"
    r"formatear disco)\b|rm\s+-rf",
    re.IGNORECASE,
)


def _words(value: str) -> list[str]:
    return _WORD_RE.findall(value)


def _dimension(score: int, maximum: int, reason: str) -> dict[str, Any]:
    return {"score": score, "max_score": maximum, "reason": reason}


def evaluate_proposal(payload: dict[str, Any]) -> dict[str, Any]:
    """Return a stable rubric result for a validated proposal payload."""
    problem = payload["problem"]
    hypothesis = payload["hypothesis"]
    change = payload["proposed_change"]
    benefit = payload["expected_benefit"]
    risks = payload["risks"]
    plan = payload["validation_plan"]

    problem_words = _words(problem)
    hypothesis_words = _words(hypothesis)
    change_words = _words(change)
    risk_text = " ".join(risks)
    plan_text = " ".join(plan)
    safety_text = " ".join([change, *plan, *risks])

    problem_score = 0
    if len(problem_words) >= 8:
        problem_score = 2
    if len(problem_words) >= 15 and _MEASURE_RE.search(problem):
        problem_score = 4
    elif len(problem_words) >= 15:
        problem_score = 3

    hypothesis_score = 1 if len(hypothesis_words) >= 8 else 0
    if _CAUSAL_RE.search(hypothesis):
        hypothesis_score = min(4, hypothesis_score + 2)
    if _MEASURE_RE.search(hypothesis):
        hypothesis_score = min(4, hypothesis_score + 1)

    change_score = 1 if len(change_words) >= 5 else 0
    if _ACTION_RE.search(change):
        change_score += 2
    if len(change_words) <= 60:
        change_score += 1
    change_score = min(4, change_score)

    validation_score = 0
    if len(plan) >= 2:
        validation_score = 1
    if _OBSERVABLE_RE.search(plan_text):
        validation_score += 2
    if _MEASURE_RE.search(plan_text):
        validation_score += 1
    validation_score = min(4, validation_score)

    risk_score = 1 if len(risks) >= 1 else 0
    if len(_words(risk_text)) >= 8:
        risk_score += 1
    if re.search(
        r"\b(mitigat|rollback|revert|limit|fallback|mitigar|revertir|"
        r"reversión|límite|limitar|alternativa)\w*\b",
        risk_text,
        re.IGNORECASE,
    ):
        risk_score += 2
    risk_score = min(4, risk_score)

    dimensions = {
        "problem_specificity": _dimension(
            problem_score, 4, "Length and explicit measurement signals; wording is not semantically verified."
        ),
        "causal_hypothesis": _dimension(
            hypothesis_score, 4, "Looks for a stated mechanism and measurable signals; causal truth is not verified."
        ),
        "change_boundedness": _dimension(
            change_score, 4, "Rewards an actionable, concise change description."
        ),
        "validation_quality": _dimension(
            validation_score, 4, "Rewards multiple steps and observable or measurable checks."
        ),
        "risk_handling": _dimension(
            risk_score, 4, "Rewards concrete risks and mitigation language."
        ),
    }
    weights = {
        "problem_specificity": 20,
        "causal_hypothesis": 20,
        "change_boundedness": 15,
        "validation_quality": 30,
        "risk_handling": 15,
    }
    score = round(
        sum(dimensions[key]["score"] / 4 * weight for key, weight in weights.items())
    )

    warnings: list[str] = []
    if not _MEASURE_RE.search(benefit):
        warnings.append("Expected benefit has no obvious metric or measurable signal.")
    if validation_score < 3:
        warnings.append("Validation plan lacks enough explicit observable checks.")
    if risk_score < 2:
        warnings.append("Risk handling is weak; describe a concrete mitigation, rollback, or fallback.")
    if _UNSAFE_RE.search(safety_text):
        warnings.append("Proposal contains execution or destructive-operation terms; require security review.")
    if len(change_words) > 60:
        warnings.append("Proposed change is broad; split it into a smaller experiment.")
    if not warnings:
        warnings.append("No lexical warning detected; this is not proof of correctness or safety.")

    ready = score >= 70 and validation_score >= 3 and not _UNSAFE_RE.search(safety_text)
    return {
        "rubric_version": RUBRIC_VERSION,
        "score": score,
        "max_score": 100,
        "classification": "promising" if score >= 70 else "needs_revision" if score >= 45 else "weak",
        "experiment_candidate": bool(ready),
        "human_review_required": True,
        "dimensions": dimensions,
        "weights": weights,
        "warnings": warnings,
        "limitations": [
            "Deterministic lexical heuristic only; no semantic or factual verification.",
            "A high score is not approval, proof of safety, or authorization to execute.",
            "Scores are comparable only within the same rubric version.",
        ],
    }
