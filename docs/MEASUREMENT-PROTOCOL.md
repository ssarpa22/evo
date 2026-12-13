# Measurement protocol and evidence hygiene (EVO 1.2)

## Purpose

EVO 1.2 adds explicit, fingerprinted measurement protocols and a local registry that distinguishes exploratory datasets from holdout datasets. It also provides robust descriptive summaries for paired observations.

This is a guardrail against accidental protocol drift and accidental reuse through EVO's API. It is **not** a secure data-access boundary: anyone with direct access to the SQLite file can bypass application-level restrictions.

## Protocol manifest

A `MeasurementManifest` is immutable and includes:

- Metric name, unit, and optimization direction (`lower` or `higher`).
- Workload, environment, baseline revision, candidate revision, and dataset fingerprints.
- Repetition count, warmup count, random seed, role, and protocol version.

The manifest fingerprint is SHA-256 over canonical JSON. Changing any protocol field changes the fingerprint. Use the same manifest for the same declared protocol; create a new one when the protocol changes.

Recommended collection order:

1. Define metric, unit, direction, workload, environment, revisions, and sample policy.
2. Register an exploratory manifest and use it for iteration/tuning.
3. Freeze the candidate and protocol before touching holdout data.
4. Register a distinct holdout manifest and claim it once for one experiment.
5. Record the returned manifest fingerprint alongside raw observations and evidence.
6. If the candidate changes after seeing holdout results, treat the holdout as consumed; collect a new independent holdout before claiming acceptance.

## Registry

`MeasurementRegistry` stores manifests and holdout claims in SQLite.

- Manifest rows are append-only using database triggers.
- A dataset fingerprint can be claimed once.
- An experiment ID can claim at most one holdout.
- Exploratory manifests cannot be claimed as holdout.
- Claims are transactional and survive process restarts.
- Re-registering the exact same manifest is idempotent.

Minimal example:

```python
from evo.measurement import MeasurementManifest, MeasurementRegistry

registry = MeasurementRegistry("measurements.sqlite3")
registry.initialize()

holdout = MeasurementManifest(
    name="latency acceptance", metric="latency", unit="ms", direction="lower",
    workload_fingerprint="workload-sha256", environment_fingerprint="env-sha256",
    baseline_revision="git:baseline", candidate_revision="git:candidate",
    dataset_fingerprint="dataset-sha256", repetitions=7, warmups=2,
    seed=42, role="holdout",
)
registry.register(holdout)
claim = registry.claim_holdout(holdout.fingerprint, "experiment-2026-001")
```

The registry stores fingerprints and metadata, not dataset contents. It cannot prove that a caller actually used the declared dataset or that no other program accessed it. For strong isolation, use separate OS identities and filesystem permissions in a future worker design.

## Paired descriptive summary

`summarize_measurements(baseline, candidate, direction=...)` requires equal-length paired arrays and a configurable minimum sample count. It rejects booleans and strings as observations, non-finite values, invalid sample policies, and unequal sample sizes.

It reports wins/losses/ties, median oriented improvement, relative median improvement when the baseline median is nonzero, median, quartiles, MAD, minimum, and maximum.

No p-values, confidence intervals, causal claims, or statistical significance are inferred. Positional pairing assumes the caller collected matched observations under the declared protocol. A large sample does not fix a biased workload.

## Safety and limitations

- This module does not execute benchmarks or candidate code.
- The holdout registry prevents accidental repeated claims through its API, not a malicious local process.
- SQLite triggers are tamper-evident guardrails, not protection from a database owner who can rewrite the file/schema.
- Dataset fingerprints are caller-supplied identifiers; EVO does not read or hash the underlying dataset.
- Environment fingerprints are caller-supplied; EVO does not independently inspect the machine.
- Holdout results must not be used for tuning. If they are, the dataset is no longer a valid untouched holdout.
