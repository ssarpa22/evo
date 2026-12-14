"""Read-only, deterministic repository inspection with line-level evidence.

Findings are investigation leads, not proof of defects. The scanner never
executes repository code, invokes shell commands, or writes into the repository.
"""
from __future__ import annotations

import ast
import hashlib
import io
import os
import tokenize
from pathlib import Path
from typing import Any

SCANNER_VERSION = "1.0"
MAX_FILES = 2_000
MAX_FILE_BYTES = 1_000_000
MAX_TOTAL_BYTES = 20_000_000
IGNORED_DIRS = {
    ".git", ".venv", "venv", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", "build", "dist", "node_modules",
}
PYTHON_SUFFIXES = {".py"}


class RepositoryScanError(ValueError):
    """The requested repository scan could not be performed safely."""


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _finding(rule_id: str, severity: str, path: str, line: int,
             message: str, evidence: str) -> dict[str, Any]:
    snippet = evidence.strip()[:240]
    return {
        "rule_id": rule_id,
        "severity": severity,
        "path": path,
        "line": max(1, line),
        "message": message,
        "evidence": snippet,
        "evidence_sha256": _sha256(snippet.encode("utf-8")),
        "limitations": "Static signal only; requires human verification.",
    }


class _RuleVisitor(ast.NodeVisitor):
    def __init__(self, relative_path: str, lines: list[str]) -> None:
        self.path = relative_path
        self.lines = lines
        self.findings: list[dict[str, Any]] = []

    def _add(self, rule: str, severity: str, node: ast.AST,
             message: str) -> None:
        line = getattr(node, "lineno", 1)
        evidence = self.lines[line - 1] if 0 < line <= len(self.lines) else ""
        self.findings.append(_finding(rule, severity, self.path, line, message, evidence))

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.type is None:
            self._add("broad-exception", "warning", node,
                      "Bare except catches every exception and can hide failures.")
        elif isinstance(node.type, ast.Name) and node.type.id in {"Exception", "BaseException"}:
            self._add("broad-exception", "info", node,
                      "Broad exception handler may conceal unexpected failures.")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"}:
            self._add("dynamic-execution", "warning", node,
                      "Dynamic code execution primitive requires careful review.")
        if (isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
                and node.func.attr in {"run", "call", "Popen", "check_call", "check_output"}
                and any(keyword.arg == "shell" and isinstance(keyword.value, ast.Constant)
                        and keyword.value.value is True for keyword in node.keywords)):
            self._add("subprocess-shell-true", "warning", node,
                      "Subprocess call enables shell interpretation.")
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._check_function(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._check_function(node)
        self.generic_visit(node)

    def _check_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        end = getattr(node, "end_lineno", node.lineno)
        length = end - node.lineno + 1
        if length > 80:
            self._add("long-function", "info", node,
                      f"Function spans {length} lines; consider whether responsibilities can be separated.")
        defaults = list(node.args.defaults) + [
            value for value in node.args.kw_defaults if value is not None
        ]
        for default in defaults:
            if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                self._add("mutable-default", "warning", node,
                          "Function uses a mutable literal default argument.")


def scan_repository(root: str | Path, *, max_files: int = MAX_FILES,
                    max_total_bytes: int = MAX_TOTAL_BYTES) -> dict[str, Any]:
    """Inspect Python source files under root and return deterministic evidence."""
    base = Path(root).expanduser().resolve()
    if not base.is_dir():
        raise RepositoryScanError("repository root must be an existing directory")
    if isinstance(max_files, bool) or not 1 <= max_files <= MAX_FILES:
        raise RepositoryScanError(f"max_files must be between 1 and {MAX_FILES}")
    if isinstance(max_total_bytes, bool) or not 1 <= max_total_bytes <= MAX_TOTAL_BYTES:
        raise RepositoryScanError(f"max_total_bytes must be between 1 and {MAX_TOTAL_BYTES}")

    candidates: list[Path] = []
    for current, directories, filenames in os.walk(base, followlinks=False):
        directories[:] = sorted(
            name for name in directories
            if name not in IGNORED_DIRS and not (Path(current) / name).is_symlink()
        )
        for filename in sorted(filenames):
            path = Path(current) / filename
            if path.suffix.lower() in PYTHON_SUFFIXES and not path.is_symlink():
                candidates.append(path)
                if len(candidates) > max_files:
                    raise RepositoryScanError(f"repository exceeds the {max_files}-file scan limit")

    findings: list[dict[str, Any]] = []
    fingerprint = hashlib.sha256()
    total_bytes = 0
    scanned = 0
    skipped = 0

    for path in sorted(candidates):
        try:
            size = path.stat().st_size
            if size > MAX_FILE_BYTES:
                relative = path.relative_to(base).as_posix()
                fingerprint.update(relative.encode("utf-8"))
                fingerprint.update(b"\\0SKIPPED:")
                fingerprint.update(str(size).encode("ascii"))
                fingerprint.update(b"\\0")
                skipped += 1
                continue
            total_bytes += size
            if total_bytes > max_total_bytes:
                raise RepositoryScanError(
                    f"repository exceeds the {max_total_bytes}-byte scan budget"
                )
            raw = path.read_bytes()
            relative = path.relative_to(base).as_posix()
            fingerprint.update(relative.encode("utf-8"))
            fingerprint.update(b"\0")
            fingerprint.update(hashlib.sha256(raw).digest())
            text = raw.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            skipped += 1
            continue

        scanned += 1
        lines = text.splitlines()
        try:
            tokens = tokenize.generate_tokens(io.StringIO(text).readline)
            for token in tokens:
                if token.type != tokenize.COMMENT:
                    continue
                upper = token.string.upper()
                for marker in ("TODO", "FIXME", "XXX"):
                    if marker in upper:
                        line_number = token.start[0]
                        evidence = lines[line_number - 1] if 0 < line_number <= len(lines) else token.string
                        findings.append(_finding(
                            "maintenance-marker", "info", relative, line_number,
                            f"Found {marker} marker in a comment; determine whether work remains.",
                            evidence,
                        ))
                        break
        except (tokenize.TokenError, IndentationError):
            # Syntax errors are reported by ast.parse below; do not guess at comment boundaries.
            pass

        try:
            tree = ast.parse(text, filename=relative)
        except SyntaxError as exc:
            line_number = exc.lineno or 1
            evidence = lines[line_number - 1] if 0 < line_number <= len(lines) else ""
            findings.append(_finding(
                "python-syntax-error", "error", relative, line_number,
                f"Python parser reports: {exc.msg}", evidence
            ))
            continue

        visitor = _RuleVisitor(relative, lines)
        visitor.visit(tree)
        findings.extend(visitor.findings)

    findings.sort(key=lambda item: (
        item["path"], item["line"], item["rule_id"], item["evidence_sha256"]
    ))
    counts: dict[str, int] = {}
    for item in findings:
        counts[item["rule_id"]] = counts.get(item["rule_id"], 0) + 1

    return {
        "schema_version": "1.0",
        "scanner_version": SCANNER_VERSION,
        "repository_fingerprint": fingerprint.hexdigest(),
        "limits": {
            "max_files": max_files,
            "max_file_bytes": MAX_FILE_BYTES,
            "max_total_bytes": max_total_bytes,
        },
        "inventory": {
            "python_files_found": len(candidates),
            "python_files_scanned": scanned,
            "files_skipped": skipped,
            "bytes_scanned": total_bytes,
        },
        "finding_count": len(findings),
        "findings_by_rule": dict(sorted(counts.items())),
        "findings": findings,
        "safety": {
            "read_only": True,
            "executes_repository_code": False,
            "uses_network": False,
            "writes_repository_files": False,
        },
        "interpretation": (
            "Findings are deterministic static signals, not verified defects. "
            "Review source context and reproduce each claim before proposing a change."
        ),
    }
