import tempfile
import unittest
from pathlib import Path

from evo.db import Store
from evo.engine import ACTIVE_POLICY_KEY, run_optimization_cycle


class EngineTests(unittest.TestCase):
    def test_first_cycle_accepts_proven_policy_and_second_stops_changing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()

            first = run_optimization_cycle(store)
            self.assertTrue(first["accepted"])
            self.assertGreater(first["improvement"], 0.0)
            self.assertGreater(first["validation_improvement"], 0.0)
            self.assertIn("validation_baseline_metrics", first)
            self.assertIn("validation_candidate_metrics", first)
            self.assertEqual(first["evaluated_candidates"], 72)

            active_policy = store.get_setting(ACTIVE_POLICY_KEY)
            self.assertIsInstance(active_policy, dict)

            second = run_optimization_cycle(store)
            self.assertFalse(second["accepted"])
            self.assertLessEqual(
                second["validation_improvement"],
                0.0001,
            )
            self.assertEqual(store.status()["cycles"], 2)
            self.assertEqual(store.status()["experiments"], 2)


if __name__ == "__main__":
    unittest.main()
