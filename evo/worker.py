"""Child-process entry point for EVO's fixed built-in experiment allowlist.

This process boundary improves timeout and failure containment. It is not an
OS sandbox: network and filesystem isolation are not enforced by this module.
"""
from __future__ import annotations

import json
import sys

from .lab import LabRequest, RunLimits, run_registered_experiment

MAX_INPUT_BYTES = 16 * 1024


def main() -> int:
    raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES:
        print(json.dumps({"ok": False, "error": "request exceeds size limit"}))
        return 2
    try:
        payload = json.loads(raw.decode("utf-8"))
        request = LabRequest.from_dict(payload)
        result = run_registered_experiment(request, RunLimits())
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError, TimeoutError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps({"ok": True, "result": result}, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
