"""Human-approved, exact-precondition edits to an EVO candidate workspace.

This applies one UTF-8 Python source replacement to the candidate copy only.
It never interprets proposal text as code or modifies the original repository.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

MAX_PATCH_BYTES = 64 * 1024
MAX_SOURCE_BYTES = 1_000_000


def apply_candidate_patch(
    workspace_manifest: str,
    patch_file: str,
    home: str,
    *,
    approved: bool = False,
) -> dict[str, Any]:
    if approved is not True:
        raise ValueError("explicit human approval is required; pass --approve")
    manifest_path = Path(workspace_manifest).expanduser().resolve()
    patch_path = Path(patch_file).expanduser().resolve()
    data_home = Path(home).expanduser().resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("schema_version") != "1.0":
        raise ValueError("invalid workspace manifest")
    workspace = manifest.get("workspace")
    if not isinstance(workspace, dict):
        raise ValueError("workspace manifest is missing workspace paths")
    baseline = Path(workspace.get("baseline", "")).expanduser().resolve()
    candidate = Path(workspace.get("candidate", "")).expanduser().resolve()
    if not baseline.is_dir() or not candidate.is_dir() or baseline == candidate:
        raise ValueError("workspace baseline and candidate must be separate existing directories")
    if candidate.parent != baseline.parent:
        raise ValueError("baseline and candidate must be sibling workspace directories")
    source_root = Path(manifest.get("source", {}).get("path", "")).expanduser().resolve()
    for protected in (source_root, baseline, candidate):
        if protected == data_home or protected in data_home.parents:
            raise ValueError("EVO data home must be outside source and workspace directories")
    for protected in (baseline, candidate):
        if patch_path == protected or protected in patch_path.parents:
            raise ValueError("patch document must be outside workspace snapshots")

    raw = patch_path.read_bytes()
    if len(raw) > MAX_PATCH_BYTES:
        raise ValueError("patch document exceeds 64 KiB")
    try:
        patch = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("patch document must be valid UTF-8 JSON") from exc
    if not isinstance(patch, dict) or set(patch) != {"schema_version", "path", "expected_sha256", "old_text", "new_text"}:
        raise ValueError("patch must contain exactly schema_version, path, expected_sha256, old_text, new_text")
    if patch["schema_version"] != "1.0":
        raise ValueError("unsupported patch schema_version")
    relative = patch["path"]
    expected = patch["expected_sha256"]
    old_text = patch["old_text"]
    new_text = patch["new_text"]
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise ValueError("patch path must be a non-empty POSIX relative path")
    relative_path = Path(relative)
    if relative_path.is_absolute() or any(part in ("", ".", "..") for part in relative.split("/")):
        raise ValueError("patch path must not be absolute or traverse directories")
    if relative_path.suffix.lower() != ".py":
        raise ValueError("only Python source files can be patched in this version")
    if not isinstance(expected, str) or len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise ValueError("expected_sha256 must be a lowercase SHA-256 digest")
    if not isinstance(old_text, str) or not old_text or not isinstance(new_text, str) or not new_text:
        raise ValueError("old_text and new_text must be non-empty strings")
    if old_text == new_text:
        raise ValueError("patch does not change the source text")

    lexical_target = candidate / relative_path
    cursor = candidate
    for part in relative_path.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise ValueError("patch target path must not contain symlinks")
    target = lexical_target.resolve()
    try:
        target.relative_to(candidate)
    except ValueError as exc:
        raise ValueError("patch target escapes candidate workspace") from exc
    if not target.is_file() or target.is_symlink():
        raise ValueError("patch target must be an existing regular file, not a symlink")
    source = target.read_bytes()
    if len(source) > MAX_SOURCE_BYTES:
        raise ValueError("patch target exceeds the 1 MB source limit")
    if hashlib.sha256(source).hexdigest() != expected:
        raise ValueError("source precondition failed: candidate file SHA-256 changed")
    try:
        decoded = source.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("patch target must be UTF-8 text") from exc
    occurrences = decoded.count(old_text)
    if occurrences != 1:
        raise ValueError(f"old_text must match exactly once; found {occurrences}")
    updated = decoded.replace(old_text, new_text, 1).encode("utf-8")
    if len(updated) > MAX_SOURCE_BYTES:
        raise ValueError("patched source exceeds the 1 MB source limit")

    reports = data_home / "lab-runs"
    reports.mkdir(parents=True, exist_ok=True)
    run_id = str(manifest.get("run_id", "workspace"))
    backup_path = reports / f"{run_id}-{relative_path.name}.before-patch"
    if backup_path.exists():
        raise ValueError("a backup for this workspace file already exists; refusing overwrite")
    backup_path.write_bytes(source)
    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".evo-tmp", dir=target.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(file_descriptor, "wb") as handle:
            handle.write(updated)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, target.stat().st_mode)
        os.replace(temporary, target)
    except Exception:
        temporary.unlink(missing_ok=True)
        backup_path.unlink(missing_ok=True)
        raise

    report = {
        "schema_version": "1.0",
        "status": "applied_to_candidate",
        "workspace_run_id": run_id,
        "target": str(target),
        "relative_path": relative,
        "before_sha256": expected,
        "after_sha256": hashlib.sha256(updated).hexdigest(),
        "backup_file": str(backup_path),
        "approval": "explicit --approve flag supplied",
        "safety": {
            "baseline_modified": False,
            "original_source_modified": False,
            "candidate_modified": True,
            "executes_code": False,
            "network_access": False,
        },
    }
    report_path = reports / f"{run_id}-{relative_path.name}-patch.json"
    temporary_report = report_path.with_suffix(".json.tmp")
    temporary_report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary_report.replace(report_path)
    report["report_file"] = str(report_path)
    return report
