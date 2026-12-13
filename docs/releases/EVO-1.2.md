# EVO 1.2.0 — Measurement integrity

## Delivered

- Immutable benchmark manifests with metric direction, unit, workload/environment/dataset fingerprints, baseline and candidate revisions, repetitions, warmups, seed, role, and protocol version.
- Canonical JSON SHA-256 fingerprints that change when any protocol field changes.
- SQLite measurement registry with append-only manifest and claim records.
- One-time holdout claims: exploratory manifests are rejected, repeated dataset claims are rejected, and one experiment cannot claim multiple holdouts.
- Paired descriptive measurement summaries with configurable minimum sample counts, wins/losses/ties, medians, quartiles, median absolute deviation, and relative improvement where defined.
- Validation for mismatched sample counts, invalid directions, non-finite observations, and malformed protocol settings.
- Documentation for protocol freeze, holdout hygiene, reproducibility, and limitations.

## Validation boundaries

The registry stores metadata and fingerprints, not dataset contents. Fingerprints and environment descriptions are supplied by the caller. The SQLite API prevents accidental reuse but is not a security boundary against a process with direct database access. Summary statistics are descriptive only; they do not establish significance or causality.

## Not included

No arbitrary code execution, worker process, scheduler, network access, model adapter, repository mutation, merge, or deployment.
