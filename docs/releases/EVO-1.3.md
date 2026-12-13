# EVO 1.3.0 — Bounded worker process

## Delivered

- Added a child-process entry point for the fixed built-in retry-policy benchmark.
- Added a parent runner with strict request validation, fixed module invocation, no shell, reduced environment, wall-clock timeout, and strict response validation.
- Added failure handling for timeout, process startup, non-zero exit, invalid JSON, invalid envelope, and incomplete result.
- Added a real child-process integration test.
- Added release-readiness verification and updated architecture/roadmap documentation.

## Security boundary

This is process separation and timeout containment, **not an OS sandbox**. It does not enforce network denial, filesystem permissions, CPU quotas, memory quotas, or a separate OS identity. Arbitrary proposal-generated code remains disabled.

## Not included

No scheduler, automatic workflow approval, model-generated code execution, repository changes, merge, or deployment.
