# EVO 0.6 — Controlled built-in experiment runner

## Delivered

- A strict request contract and a single built-in operation allowlist.
- One invocation per run; bounded request size and conservative declared limits.
- Network, subprocess, and filesystem-write permissions are rejected.
- Result envelope includes runner version, elapsed time, limits, metrics, and an explicit execution boundary.
- Tests cover invalid operations, malformed requests, unsafe permissions, invalid limits, and dispatch behavior.

## Important security limitation

This is **not** an OS sandbox. The operation runs in the EVO Python process. The elapsed-time budget is checked after return and cannot interrupt a hung operation; the memory value is a declared policy, not OS-enforced accounting. No arbitrary proposal code is executed. A real isolated worker requires a separate process/container boundary and OS-enforced limits before user-supplied code can ever be considered.

## CLI/API

The Python API is currently internal to the package:

`LabRequest.from_dict({...})` followed by `run_registered_experiment(request)`.

No proposal is automatically promoted or executed. The caller must explicitly construct the one allowlisted request.
