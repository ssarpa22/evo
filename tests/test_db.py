import tempfile
import unittest
from pathlib import Path

from evo.db import Store


class StoreTests(unittest.TestCase):
    def test_settings_and_events_persist(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "nested" / "evo.sqlite3")
            store.initialize()
            store.set_setting("sample", {"value": 42})
            self.assertEqual(store.get_setting("sample"), {"value": 42})
            stats = store.status()
            self.assertEqual(stats["events"], 1)
            self.assertEqual(stats["cycles"], 0)

    def test_recovery_marks_orphaned_cycles_and_records_event(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            cycle_id = store.start_cycle()

            recovered = store.recover_interrupted_cycles()

            self.assertEqual(recovered, 1)
            cycle = store.recent_cycles()[0]
            self.assertEqual(cycle["id"], cycle_id)
            self.assertEqual(cycle["status"], "interrupted")
            self.assertEqual(cycle["accepted"], 0)
            self.assertIsNotNone(cycle["finished_at"])
            self.assertIn("interrupted", cycle["summary"])
            stats = store.status()
            self.assertEqual(stats["interrupted_cycles"], 1)
            self.assertEqual(stats["events"], 2)

    def test_recovery_is_idempotent_when_no_cycles_are_running(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()

            self.assertEqual(store.recover_interrupted_cycles(), 0)
            self.assertEqual(store.recover_interrupted_cycles(), 0)
            self.assertEqual(store.status()["events"], 1)


if __name__ == "__main__":
    unittest.main()
