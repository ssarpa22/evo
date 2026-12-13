"""Measurement contracts and a local holdout-use registry.

The registry prevents accidental reuse through its API. It is not a security
boundary: a process with direct database access can bypass application rules.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from statistics import median
from typing import Iterable, Literal

Role = Literal["exploratory", "holdout"]
Direction = Literal["lower", "higher"]


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _text(value: object, field: str, limit: int = 200) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{field} must be a non-empty string of at most {limit} characters")
    return value.strip()


@dataclass(frozen=True)
class MeasurementManifest:
    """Pre-register the protocol before collecting measurements."""
    name: str
    metric: str
    unit: str
    direction: Direction
    workload_fingerprint: str
    environment_fingerprint: str
    baseline_revision: str
    candidate_revision: str
    dataset_fingerprint: str
    repetitions: int = 5
    warmups: int = 1
    seed: int = 0
    role: Role = "exploratory"
    protocol_version: str = "1"

    def __post_init__(self) -> None:
        for field in ("name", "metric", "unit", "workload_fingerprint",
                      "environment_fingerprint", "baseline_revision",
                      "candidate_revision", "dataset_fingerprint", "protocol_version"):
            _text(getattr(self, field), field)
        if self.direction not in ("lower", "higher"):
            raise ValueError("direction must be 'lower' or 'higher'")
        if self.role not in ("exploratory", "holdout"):
            raise ValueError("role must be 'exploratory' or 'holdout'")
        if isinstance(self.repetitions, bool) or not isinstance(self.repetitions, int) or not 2 <= self.repetitions <= 1000:
            raise ValueError("repetitions must be an integer from 2 to 1000")
        if isinstance(self.warmups, bool) or not isinstance(self.warmups, int) or not 0 <= self.warmups <= 100:
            raise ValueError("warmups must be an integer from 0 to 100")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int) or not -(2**31) <= self.seed < 2**31:
            raise ValueError("seed must be a signed 32-bit integer")
        if self.baseline_revision == self.candidate_revision:
            raise ValueError("baseline and candidate revisions must differ")

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(_canonical(self.to_dict()).encode("utf-8")).hexdigest()


def summarize_measurements(
    baseline: Iterable[float], candidate: Iterable[float], *,
    direction: Direction, minimum_samples: int = 5,
) -> dict[str, object]:
    """Return robust descriptive summaries; never claims statistical significance."""
    if direction not in ("lower", "higher"):
        raise ValueError("direction must be 'lower' or 'higher'")
    if isinstance(minimum_samples, bool) or not isinstance(minimum_samples, int) or minimum_samples < 2:
        raise ValueError("minimum_samples must be an integer >= 2")

    def values(source: Iterable[float], label: str) -> list[float]:
        try:
            raw = list(source)
        except TypeError as exc:
            raise ValueError(f"{label} must be an iterable of numeric values") from exc
        if any(isinstance(item, bool) or not isinstance(item, (int, float)) for item in raw):
            raise ValueError(f"{label} must contain numeric values, not booleans or strings")
        try:
            result = [float(item) for item in raw]
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{label} must contain numeric values") from exc
        if len(result) < minimum_samples:
            raise ValueError(f"{label} requires at least {minimum_samples} samples")
        if any(not math.isfinite(item) for item in result):
            raise ValueError(f"{label} must contain only finite values")
        return result

    before = values(baseline, "baseline")
    after = values(candidate, "candidate")
    if len(before) != len(after):
        raise ValueError("paired comparison requires equal sample counts")

    deltas = [a - b for b, a in zip(before, after)]
    oriented = [-d if direction == "lower" else d for d in deltas]
    wins = sum(d > 0 for d in oriented)
    losses = sum(d < 0 for d in oriented)
    ties = len(oriented) - wins - losses

    def spread(items: list[float]) -> dict[str, float]:
        ordered = sorted(items)
        mid = median(ordered)
        return {
            "median": mid,
            "q1": median(ordered[:len(ordered)//2]) if len(ordered) > 2 else ordered[0],
            "q3": median(ordered[(len(ordered)+1)//2:]) if len(ordered) > 2 else ordered[-1],
            "mad": median([abs(item - mid) for item in ordered]),
            "minimum": ordered[0],
            "maximum": ordered[-1],
        }

    baseline_summary = spread(before)
    candidate_summary = spread(after)
    median_delta = median(oriented)
    denominator = abs(baseline_summary["median"])
    relative = (median_delta / denominator * 100) if denominator else None
    return {
        "method": "paired_descriptive_v1",
        "direction": direction,
        "sample_count": len(before),
        "wins": wins,
        "losses": losses,
        "ties": ties,
        "median_oriented_improvement": median_delta,
        "relative_median_improvement_percent": relative,
        "baseline": baseline_summary,
        "candidate": candidate_summary,
        "limitations": [
            "Descriptive paired summary only; no p-value, confidence interval, or causal claim.",
            "Pairing is positional and assumes observations were collected under a predeclared matched protocol.",
            "Results are only as representative as the supplied workload and environment.",
        ],
    }


class MeasurementRegistry:
    """SQLite registry for immutable protocols and single-use holdout claims."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def _session(self):
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._session() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS measurement_manifests (
                    fingerprint TEXT PRIMARY KEY,
                    dataset_fingerprint TEXT NOT NULL UNIQUE,
                    role TEXT NOT NULL CHECK(role IN ('exploratory','holdout')),
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS holdout_claims (
                    dataset_fingerprint TEXT PRIMARY KEY
                        REFERENCES measurement_manifests(dataset_fingerprint),
                    experiment_id TEXT NOT NULL UNIQUE,
                    protocol_fingerprint TEXT NOT NULL,
                    claimed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TRIGGER IF NOT EXISTS measurement_manifests_no_update
                BEFORE UPDATE ON measurement_manifests
                BEGIN SELECT RAISE(ABORT, 'measurement manifests are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS measurement_manifests_no_delete
                BEFORE DELETE ON measurement_manifests
                BEGIN SELECT RAISE(ABORT, 'measurement manifests are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS holdout_claims_no_update
                BEFORE UPDATE ON holdout_claims
                BEGIN SELECT RAISE(ABORT, 'holdout claims are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS holdout_claims_no_delete
                BEFORE DELETE ON holdout_claims
                BEGIN SELECT RAISE(ABORT, 'holdout claims are immutable'); END;
            """)

    def register(self, manifest: MeasurementManifest) -> dict[str, object]:
        if not isinstance(manifest, MeasurementManifest):
            raise TypeError("manifest must be a MeasurementManifest")
        payload = _canonical(manifest.to_dict())
        with self._session() as db:
            existing = db.execute(
                "SELECT role, payload FROM measurement_manifests WHERE fingerprint=?",
                (manifest.fingerprint,),
            ).fetchone()
            if existing:
                if existing["payload"] != payload:
                    raise ValueError("manifest fingerprint collision")
                return {"fingerprint": manifest.fingerprint, "created": False, "role": manifest.role}
            db.execute(
                "INSERT INTO measurement_manifests(fingerprint, dataset_fingerprint, role, payload) VALUES(?,?,?,?)",
                (manifest.fingerprint, manifest.dataset_fingerprint, manifest.role, payload),
            )
        return {"fingerprint": manifest.fingerprint, "created": True, "role": manifest.role}

    def claim_holdout(self, manifest_fingerprint: str, experiment_id: str) -> dict[str, object]:
        """Authorize one evaluation attempt; repeated or exploratory use is rejected."""
        _text(manifest_fingerprint, "manifest_fingerprint", 64)
        _text(experiment_id, "experiment_id", 128)
        with self._session() as db:
            db.execute("BEGIN IMMEDIATE")
            manifest = db.execute(
                "SELECT role, payload FROM measurement_manifests WHERE fingerprint=?",
                (manifest_fingerprint,),
            ).fetchone()
            if manifest is None:
                raise ValueError("unknown dataset fingerprint")
            if manifest["role"] != "holdout":
                raise ValueError("exploratory datasets cannot be used as holdout evidence")
            payload = json.loads(manifest["payload"])
            dataset_fingerprint = payload["dataset_fingerprint"]
            try:
                db.execute(
                    "INSERT INTO holdout_claims(dataset_fingerprint, experiment_id, protocol_fingerprint) VALUES(?,?,?)",
                    (dataset_fingerprint, experiment_id, manifest_fingerprint),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("holdout dataset or experiment has already been claimed") from exc
        return {"dataset_fingerprint": dataset_fingerprint, "experiment_id": experiment_id,
                "protocol_fingerprint": manifest_fingerprint, "authorized": True}

    def list_manifests(self, role: Role | None = None) -> list[dict[str, object]]:
        if role is not None and role not in ("exploratory", "holdout"):
            raise ValueError("invalid role")
        with self._session() as db:
            if role is None:
                rows = db.execute(
                    "SELECT fingerprint, role, payload, created_at FROM measurement_manifests ORDER BY created_at, fingerprint"
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT fingerprint, role, payload, created_at FROM measurement_manifests WHERE role=? ORDER BY created_at, fingerprint",
                    (role,),
                ).fetchall()
        return [{"fingerprint": row["fingerprint"], "role": row["role"],
                 "manifest": json.loads(row["payload"]), "created_at": row["created_at"]} for row in rows]
