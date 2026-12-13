"""Explicit, human-gated workflow state machine; never schedules or executes code."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Any


STATES = {"received", "reviewed", "accepted", "planned", "approved", "completed", "rejected", "blocked"}
TRANSITIONS = {
    "received": {"reviewed"},
    "reviewed": {"accepted", "rejected"},
    "accepted": {"planned"},
    "planned": {"approved"},
    "approved": {"completed", "blocked"},
    "blocked": {"planned"},
    "completed": set(),
    "rejected": set(),
}


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


@dataclass(frozen=True)
class WorkflowEvent:
    sequence: int
    previous_hash: str
    event_hash: str
    from_state: str
    to_state: str
    actor: str
    rationale: str
    evidence_ref: str | None


@dataclass(frozen=True)
class Workflow:
    workflow_id: str
    state: str = "received"
    events: tuple[WorkflowEvent, ...] = ()

    def transition(
        self,
        target: str,
        *,
        actor: str,
        rationale: str,
        human_approval: bool = False,
        evidence_ref: str | None = None,
    ) -> "Workflow":
        if target not in STATES:
            raise ValueError("unknown workflow state")
        if target not in TRANSITIONS[self.state]:
            raise ValueError(f"transition {self.state} -> {target} is not allowed")
        if not isinstance(actor, str) or not 1 <= len(actor.strip()) <= 80:
            raise ValueError("actor must contain 1 to 80 characters")
        if not isinstance(rationale, str) or not 1 <= len(rationale.strip()) <= 2000:
            raise ValueError("rationale must contain 1 to 2000 characters")
        if target == "approved" and human_approval is not True:
            raise ValueError("approved state requires explicit human_approval=True")
        if target != "approved" and human_approval:
            raise ValueError("human_approval flag is only valid for approval transition")
        if target == "completed" and (not isinstance(evidence_ref, str) or not evidence_ref.strip()):
            raise ValueError("completion requires an evidence_ref")
        if target != "completed" and evidence_ref is not None:
            raise ValueError("evidence_ref is only valid when completing a workflow")

        previous_hash = self.events[-1].event_hash if self.events else "0" * 64
        body = {
            "sequence": len(self.events) + 1,
            "previous_hash": previous_hash,
            "from_state": self.state,
            "to_state": target,
            "actor": actor.strip(),
            "rationale": rationale.strip(),
            "evidence_ref": evidence_ref,
        }
        event_hash = sha256(_canonical(body).encode("utf-8")).hexdigest()
        event = WorkflowEvent(
            sequence=body["sequence"], previous_hash=previous_hash, event_hash=event_hash,
            from_state=self.state, to_state=target, actor=actor.strip(),
            rationale=rationale.strip(), evidence_ref=evidence_ref,
        )
        return Workflow(workflow_id=self.workflow_id, state=target, events=self.events + (event,))

    def verify_history(self) -> bool:
        state = "received"
        previous_hash = "0" * 64
        for expected, event in enumerate(self.events, start=1):
            if event.sequence != expected or event.from_state != state or event.previous_hash != previous_hash:
                return False
            body = {
                "sequence": event.sequence, "previous_hash": event.previous_hash,
                "from_state": event.from_state, "to_state": event.to_state,
                "actor": event.actor, "rationale": event.rationale,
                "evidence_ref": event.evidence_ref,
            }
            if sha256(_canonical(body).encode("utf-8")).hexdigest() != event.event_hash:
                return False
            if event.to_state not in TRANSITIONS.get(state, set()):
                return False
            state = event.to_state
            previous_hash = event.event_hash
        return state == self.state
