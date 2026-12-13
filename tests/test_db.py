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


if __name__ == "__main__":
    unittest.main()
