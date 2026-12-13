import math
import sqlite3
import tempfile
from contextlib import closing
import unittest
from pathlib import Path

from evo.measurement import MeasurementManifest, MeasurementRegistry, summarize_measurements


def manifest(*, role="exploratory", dataset="dataset-sha-256-a", **changes):
    values = dict(
        name="latency benchmark", metric="latency", unit="ms", direction="lower",
        workload_fingerprint="workload-v1", environment_fingerprint="python312-win",
        baseline_revision="base-abc", candidate_revision="candidate-def",
        dataset_fingerprint=dataset, repetitions=5, warmups=2, seed=42, role=role,
    )
    values.update(changes)
    return MeasurementManifest(**values)


class MeasurementManifestTests(unittest.TestCase):
    def test_manifest_is_immutable_and_fingerprinted_deterministically(self):
        first = manifest()
        second = manifest()
        self.assertEqual(first.fingerprint, second.fingerprint)
        self.assertEqual(len(first.fingerprint), 64)
        with self.assertRaises((AttributeError, TypeError)):
            first.metric = "throughput"

    def test_every_protocol_dimension_changes_fingerprint(self):
        original = manifest()
        for field, value in (
            ("metric", "throughput"), ("unit", "ops/s"), ("direction", "higher"),
            ("workload_fingerprint", "workload-v2"), ("environment_fingerprint", "linux"),
            ("baseline_revision", "base-2"), ("candidate_revision", "candidate-2"),
            ("dataset_fingerprint", "dataset-b"), ("repetitions", 9),
            ("warmups", 0), ("seed", 7), ("role", "holdout"),
        ):
            with self.subTest(field=field):
                self.assertNotEqual(original.fingerprint, manifest(**{field: value}).fingerprint)

    def test_rejects_invalid_direction_role_and_sample_settings(self):
        for kwargs in (
            {"direction": "faster"}, {"role": "production"}, {"repetitions": 1},
            {"repetitions": True}, {"warmups": -1}, {"warmups": 101},
            {"seed": 2**31}, {"candidate_revision": "base-abc"},
            {"metric": " "}, {"unit": "x" * 201},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                manifest(**kwargs)


class MeasurementSummaryTests(unittest.TestCase):
    def test_lower_is_better_orients_improvements_positive(self):
        result = summarize_measurements([100, 102, 98, 101, 99], [90, 91, 89, 90, 90],
                                        direction="lower")
        self.assertEqual(result["wins"], 5)
        self.assertEqual(result["losses"], 0)
        self.assertEqual(result["median_oriented_improvement"], 10)
        self.assertAlmostEqual(result["relative_median_improvement_percent"], 10)

    def test_higher_is_better_orients_improvements_positive(self):
        result = summarize_measurements([10, 11, 9, 10, 12], [12, 13, 10, 11, 14],
                                        direction="higher")
        self.assertEqual(result["wins"], 5)
        self.assertEqual(result["median_oriented_improvement"], 2)

    def test_counts_wins_losses_and_ties(self):
        result = summarize_measurements([1, 2, 3, 4], [2, 1, 3, 5],
                                        direction="higher", minimum_samples=4)
        self.assertEqual((result["wins"], result["losses"], result["ties"]), (2, 1, 1))

    def test_reports_robust_spread_and_limitations(self):
        result = summarize_measurements([1, 2, 3, 4, 5], [2, 3, 4, 5, 6],
                                        direction="higher")
        self.assertIn("mad", result["baseline"])
        self.assertIn("q1", result["candidate"])
        self.assertTrue(any("no p-value" in item for item in result["limitations"]))

    def test_zero_baseline_median_has_no_relative_percent(self):
        result = summarize_measurements([0, 0, 0], [1, 2, 3], direction="higher",
                                        minimum_samples=3)
        self.assertIsNone(result["relative_median_improvement_percent"])

    def test_rejects_unequal_paired_samples(self):
        with self.assertRaisesRegex(ValueError, "equal sample counts"):
            summarize_measurements([1, 2, 3], [2, 3], direction="higher", minimum_samples=2)

    def test_enforces_configured_minimum_samples(self):
        with self.assertRaisesRegex(ValueError, "at least 6"):
            summarize_measurements([1, 2, 3, 4, 5], [2, 3, 4, 5, 6],
                                   direction="higher", minimum_samples=6)

    def test_rejects_nan_infinity_and_non_numeric_values(self):
        for invalid in (float("nan"), float("inf"), float("-inf"), "not-a-number", True):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                summarize_measurements([1, 2, 3], [1, 2, invalid],
                                       direction="higher", minimum_samples=3)

    def test_rejects_boolean_minimum_and_invalid_direction(self):
        with self.assertRaises(ValueError):
            summarize_measurements([1, 2], [2, 3], direction="higher", minimum_samples=True)
        with self.assertRaises(ValueError):
            summarize_measurements([1, 2], [2, 3], direction="sideways")


class MeasurementRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.registry = MeasurementRegistry(Path(self.temp.name) / "measurements.sqlite3")
        self.registry.initialize()

    def tearDown(self):
        self.temp.cleanup()

    def test_register_is_idempotent(self):
        item = manifest()
        self.assertTrue(self.registry.register(item)["created"])
        self.assertFalse(self.registry.register(item)["created"])
        self.assertEqual(len(self.registry.list_manifests()), 1)

    def test_holdout_requires_registered_manifest_and_is_single_use(self):
        item = manifest(role="holdout")
        self.registry.register(item)
        claim = self.registry.claim_holdout(item.fingerprint, "experiment-1")
        self.assertTrue(claim["authorized"])
        with self.assertRaisesRegex(ValueError, "already been claimed"):
            self.registry.claim_holdout(item.fingerprint, "experiment-2")

    def test_exploratory_manifest_cannot_be_claimed_as_holdout(self):
        item = manifest(role="exploratory")
        self.registry.register(item)
        with self.assertRaisesRegex(ValueError, "exploratory"):
            self.registry.claim_holdout(item.fingerprint, "experiment-1")

    def test_unknown_manifest_cannot_be_claimed(self):
        with self.assertRaisesRegex(ValueError, "unknown"):
            self.registry.claim_holdout("a" * 64, "experiment-1")

    def test_one_experiment_cannot_claim_two_holdouts(self):
        first = manifest(role="holdout", dataset="dataset-1")
        second = manifest(role="holdout", dataset="dataset-2")
        self.registry.register(first)
        self.registry.register(second)
        self.registry.claim_holdout(first.fingerprint, "experiment-same")
        with self.assertRaisesRegex(ValueError, "already been claimed"):
            self.registry.claim_holdout(second.fingerprint, "experiment-same")

    def test_duplicate_dataset_fingerprint_cannot_be_registered_twice(self):
        first = manifest(role="holdout", dataset="shared-dataset")
        second = manifest(role="holdout", dataset="shared-dataset", seed=999)
        self.registry.register(first)
        with self.assertRaises(sqlite3.IntegrityError):
            self.registry.register(second)

    def test_manifests_are_append_only(self):
        item = manifest()
        self.registry.register(item)
        with closing(sqlite3.connect(self.registry.path)) as db:
            with db:
                with self.assertRaisesRegex(sqlite3.IntegrityError, "immutable"):
                    db.execute("UPDATE measurement_manifests SET role='holdout'")
                with self.assertRaisesRegex(sqlite3.IntegrityError, "immutable"):
                    db.execute("DELETE FROM measurement_manifests")

    def test_claims_are_append_only(self):
        item = manifest(role="holdout")
        self.registry.register(item)
        self.registry.claim_holdout(item.fingerprint, "experiment-1")
        with closing(sqlite3.connect(self.registry.path)) as db:
            with db:
                with self.assertRaisesRegex(sqlite3.IntegrityError, "immutable"):
                    db.execute("DELETE FROM holdout_claims")

    def test_list_can_filter_by_role(self):
        exploratory = manifest()
        holdout = manifest(role="holdout", dataset="holdout-data")
        self.registry.register(exploratory)
        self.registry.register(holdout)
        self.assertEqual(len(self.registry.list_manifests("exploratory")), 1)
        self.assertEqual(len(self.registry.list_manifests("holdout")), 1)
        with self.assertRaises(ValueError):
            self.registry.list_manifests("invalid")

    def test_reopen_preserves_registry_and_claim(self):
        item = manifest(role="holdout")
        self.registry.register(item)
        self.registry.claim_holdout(item.fingerprint, "experiment-1")
        reopened = MeasurementRegistry(self.registry.path)
        self.assertEqual(len(reopened.list_manifests("holdout")), 1)
        with self.assertRaisesRegex(ValueError, "already been claimed"):
            reopened.claim_holdout(item.fingerprint, "experiment-2")


if __name__ == "__main__":
    unittest.main()
