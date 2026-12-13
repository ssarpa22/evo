# EVO 1.0 release criteria

A release candidate is acceptable only when all of the following are true:

- [ ] Package metadata and runtime version both report 1.0.0.
- [ ] Python 3.12 and 3.13 tests pass on Windows and Linux.
- [ ] Proposal intake remains strict, bounded, and idempotent.
- [ ] Review snapshots, decisions, and plans remain linked to the exact proposal fingerprint.
- [ ] No proposal-supplied text is interpreted as code or shell input.
- [ ] The built-in runner rejects operations outside its fixed allowlist.
- [ ] Network, subprocess, and filesystem writes remain disabled in the runner contract.
- [ ] Paired evidence enforces the configured sample minimum and reports descriptive limitations.
- [ ] Evidence ledger verifies payload digests and chain continuity.
- [ ] Workflow approval cannot be skipped and completion requires evidence.
- [ ] Release checks are read-only and use a temporary database.
- [ ] Human review is required before any external action.

Passing these checks is not a security certification, statistical proof, or production readiness assessment. They are bounded software release checks.
