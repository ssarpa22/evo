# EVO 2.1.0 — Repository intelligence

## Added

- Deterministic, read-only Python repository scanner.
- Stable repository fingerprint and line-level SHA-256 evidence references.
- Initial static signals for maintenance markers, broad exception handling,
  dynamic execution, shell-enabled subprocess calls, mutable defaults,
  long functions, and syntax errors.
- Bounded traversal and file-size budgets.
- CLI command: evo repo scan --root .
- Release-readiness probe for scanner evidence and read-only guarantees.

## Safety and limitations

The scanner does not execute repository code, invoke shell commands, use the
network, or write into the scanned repository. Findings are static signals,
not confirmed defects. Only Python source is scanned. Human review and
reproduction remain required. No automatic code edits, approvals, merges, or
deployments are performed.
