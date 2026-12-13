# Bounded worker process (EVO 1.3)

## What it adds

EVO 1.3 can execute its existing fixed, built-in retry-policy benchmark in a separate Python child process. The parent:

- Accepts only an already validated `LabRequest`.
- Invokes the current interpreter with the fixed module command `python -m evo.worker`; no shell is used.
- Sends one bounded JSON request over stdin.
- Uses a reduced environment allowlist rather than forwarding the parent's complete environment.
- Enforces a hard wall-clock timeout through the subprocess API.
- Validates the child's JSON envelope, completion status, exit code, and output size.
- Converts startup, timeout, exit, and protocol failures into `WorkerError`.

The child accepts only the existing allowlisted operation. Proposal text is never executed, imported, or interpreted as a command.

## Example

```python
from evo.lab import LabRequest
from evo.worker_runner import run_in_worker

request = LabRequest.from_dict({
    "operation": "retry_policy_benchmark",
    "parameters": {},
})
result = run_in_worker(request, timeout_seconds=20)
```

## Explicit security boundary

This is **process separation and timeout containment, not an OS sandbox**.

The current implementation does not:
- Disable network access at the OS level.
- Enforce kernel memory/CPU quotas.
- Restrict filesystem access with OS permissions.
- Run under a separate low-privilege OS identity.
- Prevent a compromised interpreter or dependency from accessing resources available to the user.

The worker is safe to use only because its dispatch surface remains a fixed built-in operation with no user-supplied code. Do not add arbitrary script execution to this worker. A future security milestone must independently implement and test OS-level restrictions on Windows and Linux before considering untrusted code execution.

## Failure semantics

A timeout raises `WorkerError`; a failed or malformed child response is never treated as a completed experiment. The caller must persist failure evidence explicitly. The worker does not retry automatically, mutate settings, approve a workflow, or integrate changes.
