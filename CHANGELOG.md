# Changelog

## 2.0.0 — 2026-12-13

- Consolidated persistent research workflows, measurement integrity, bounded worker execution, and optional local proposal generation into the EVO 2.0 release line.
- Added the `evo release-check` command to run local release contracts without initializing the user's database.
- Kept all generated proposals inert and all workflow approvals explicit.


## 1.4.0 — 2026-12-13

- Added a provider-neutral proposal generation interface and deterministic offline mock.
- Added optional loopback-only Ollama generation with strict proposal-contract validation.
- Disabled redirects and proxy routing; bounded prompt, response size, timeout, and model output.
- Generated proposals remain inert and require explicit human review and storage.


## 1.3.0 — 2026-12-13

- Added a bounded child-process runner for the existing fixed, allowlisted experiment operation.
- Added hard wall-timeout handling, reduced child environment, strict JSON IPC, and failure validation.
- Added explicit documentation that process separation is not an OS sandbox.


## 1.2.0 — 2026-12-13

- Added immutable measurement protocol manifests with canonical SHA-256 fingerprints.
- Added a SQLite registry separating exploratory and holdout datasets with single-use holdout claims.
- Added robust paired descriptive summaries and strict sample/value validation.
- Documented holdout hygiene and the limits of caller-supplied fingerprints.


## 1.1.0 — 2026-12-13

- Connected accepted proposal, immutable review, human decision, and non-executable plan records to persistent SQLite research workflows.
- Added append-only, SHA-256 hash-chained workflow events with atomic state transitions and restart-safe continuation.
- Added verified, versioned workflow export/import with idempotent re-import and local-reference requirements.
- Added CLI commands for workflow start, list, show, transition, verify, export, and import.
- Added lifecycle, integrity, idempotency, and import/export regression coverage.
- Evidence references remain opaque IDs; no autonomous scheduling or proposal execution was introduced.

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
