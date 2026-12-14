# Repository intelligence

EVO 2.1 begins with a deterministic, read-only Python repository scanner.

## Run

From the repository root:

    .\.venv\Scripts\python.exe -m evo repo scan --root .

The command prints a JSON report. It does not initialize or access EVO's SQLite
database, execute project code, invoke shell commands, use the network, or write
into the scanned repository.

## Evidence contract

Each finding includes a stable rule ID, severity, repository-relative path,
line number, short source excerpt, and SHA-256 digest of that excerpt. The
repository fingerprint is computed from sorted relative paths and file hashes.
The report is deterministic for an unchanged source tree.

Maintenance markers are detected only in Python comment tokens, not inside strings or docstrings. The first rules identify broad exception handlers,
dynamic execution calls, subprocess calls with shell=True, mutable literal
function defaults, long functions, and Python syntax errors.

## Limits

Only Python source files are scanned. Virtual environments, VCS metadata,
build outputs, caches, and dependency directories are excluded. A file-count,
per-file-size, and total-byte budget bounds work. Static findings are leads,
not proof of defects; each must be reviewed and reproduced.

The scanner does not auto-edit, auto-approve, merge, deploy, or execute code.
