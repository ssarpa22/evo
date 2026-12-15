# Changelog

## Unreleased (1.1 work)

- Schema v4: persistent `workflows` and append-only, hash-chained `workflow_events`, linked by ID to the proposal, review, decision and plan that justify each transition.
- Transitions are gated on persisted records (review before `reviewed`, latest accept/reject decision before `accepted`/`rejected`, plan tied to the accept decision before `planned`/`approved`, an evidence record that exists in the ledger before `completed`). Approval still requires an explicit human flag.
- Tampered workflow history is reported as `corrupt` and blocks further transitions.
- New CLI: `evo workflow start|show|advance`, `evo export`, `evo verify-export`. Exports carry a SHA-256 manifest and re-verify every workflow hash chain and cross-reference.
- Import/restore is not implemented yet.

## 1.0.0 — 2026-12-13

- Added controlled built-in experiment runner (0.6).
- Added paired repeatability evidence evaluator (0.7).
- Added append-only hash-chained evidence memory (0.8).
- Added human-gated workflow orchestration state machine (0.9).
- Added read-only release-readiness checks and 1.0.0 package metadata.
- Enforced configured minimum paired sample count.
- Explicitly retained non-goals: no arbitrary code execution, model-weight changes, automatic merges, or deployments.

## 0.5

- Persisted immutable proposal reviews, human decisions, and experiment-plan drafts.
- Added 223-case regression suite.
