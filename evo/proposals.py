"""Strict, dependency-free proposal contract for external improvement ideas.

Proposals are untrusted data. This module validates and normalizes them; it
never imports, evaluates, or executes proposed code or instructions.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

CONTRACT_VERSION = "1.0"
MAX_PROPOSAL_BYTES = 65_536
ALLOWED_SCOPES = frozenset(
    {"documentation", "tests", "benchmark", "runtime", "architecture"}
)
REQUIRED_FIELDS = frozenset(
    {
        "schema_version",
        "title",
        "problem",
        "hypothesis",
        "proposed_change",
        "expected_benefit",
        "risks",
        "validation_plan",
        "scope",
        "created_by",
    }
)
TEXT_LIMITS = {
    "title": 120,
    "problem": 2_000,
    "hypothesis": 2_000,
    "proposed_change": 4_000,
    "expected_benefit": 1_500,
    "created_by": 80,
}


def _reject_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant is not allowed: {value}")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _required_text(payload: dict[str, Any], field: str, maximum: int) -> str:
    value = payload[field]
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{field} must not be empty")
    if len(normalized) > maximum:
        raise ValueError(f"{field} exceeds {maximum} characters")
    if any(ord(char) < 32 and char not in "\n\r\t" for char in normalized):
        raise ValueError(f"{field} contains unsupported control characters")
    return normalized


def _string_list(payload: dict[str, Any], field: str) -> tuple[str, ...]:
    value = payload[field]
    if not isinstance(value, list) or not 1 <= len(value) <= 8:
        raise ValueError(f"{field} must be an array with 1 to 8 items")
    normalized: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str):
            raise ValueError(f"{field}[{index}] must be a string")
        item = item.strip()
        if not item:
            raise ValueError(f"{field}[{index}] must not be empty")
        if len(item) > 500:
            raise ValueError(f"{field}[{index}] exceeds 500 characters")
        if any(ord(char) < 32 and char not in "\n\r\t" for char in item):
            raise ValueError(f"{field}[{index}] contains unsupported control characters")
        normalized.append(item)
    return tuple(normalized)


@dataclass(frozen=True)
class Proposal:
    """Validated proposal metadata; content remains inert text."""

    proposal_id: str
    fingerprint: str
    created_at: str
    title: str
    problem: str
    hypothesis: str
    proposed_change: str
    expected_benefit: str
    risks: tuple[str, ...]
    validation_plan: tuple[str, ...]
    scope: str
    created_by: str

    def to_payload(self) -> dict[str, Any]:
        return {
            "schema_version": CONTRACT_VERSION,
            "title": self.title,
            "problem": self.problem,
            "hypothesis": self.hypothesis,
            "proposed_change": self.proposed_change,
            "expected_benefit": self.expected_benefit,
            "risks": list(self.risks),
            "validation_plan": list(self.validation_plan),
            "scope": self.scope,
            "created_by": self.created_by,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "fingerprint": self.fingerprint,
            "created_at": self.created_at,
            **self.to_payload(),
        }


def parse_proposal_json(raw: str | bytes) -> Proposal:
    """Parse a bounded JSON document and enforce the exact v1 contract."""
    if isinstance(raw, bytes):
        if len(raw) > MAX_PROPOSAL_BYTES:
            raise ValueError("proposal exceeds the 64 KiB size limit")
        try:
            raw = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("proposal must be valid UTF-8") from exc
    elif not isinstance(raw, str):
        raise ValueError("proposal input must be UTF-8 text")
    else:
        try:
            encoded_input = raw.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ValueError("proposal contains invalid Unicode") from exc
        if len(encoded_input) > MAX_PROPOSAL_BYTES:
            raise ValueError("proposal exceeds the 64 KiB size limit")

    try:
        payload = json.loads(
            raw,
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise ValueError(f"invalid JSON: {exc}") from exc

    if not isinstance(payload, dict):
        raise ValueError("proposal must be a JSON object")
    if set(payload) != REQUIRED_FIELDS:
        missing = sorted(REQUIRED_FIELDS - set(payload))
        unexpected = sorted(set(payload) - REQUIRED_FIELDS)
        raise ValueError(
            f"proposal fields mismatch; missing={missing}, unexpected={unexpected}"
        )
    if payload["schema_version"] != CONTRACT_VERSION:
        raise ValueError(f"schema_version must be '{CONTRACT_VERSION}'")

    normalized = {
        field: _required_text(payload, field, limit)
        for field, limit in TEXT_LIMITS.items()
    }
    scope = payload["scope"]
    if not isinstance(scope, str) or scope not in ALLOWED_SCOPES:
        raise ValueError(f"scope must be one of: {', '.join(sorted(ALLOWED_SCOPES))}")

    risks = _string_list(payload, "risks")
    validation_plan = _string_list(payload, "validation_plan")
    canonical = {
        "schema_version": CONTRACT_VERSION,
        **normalized,
        "risks": list(risks),
        "validation_plan": list(validation_plan),
        "scope": scope,
    }
    canonical_json = json.dumps(
        canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    try:
        canonical_bytes = canonical_json.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("proposal contains invalid Unicode") from exc
    fingerprint = hashlib.sha256(canonical_bytes).hexdigest()

    return Proposal(
        proposal_id=str(uuid.uuid4()),
        fingerprint=fingerprint,
        created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        title=normalized["title"],
        problem=normalized["problem"],
        hypothesis=normalized["hypothesis"],
        proposed_change=normalized["proposed_change"],
        expected_benefit=normalized["expected_benefit"],
        risks=risks,
        validation_plan=validation_plan,
        scope=scope,
        created_by=normalized["created_by"],
    )
