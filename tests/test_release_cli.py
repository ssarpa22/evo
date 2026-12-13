import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from evo.cli import main


class ReleaseCheckCliTests(unittest.TestCase):
    def test_release_check_runs_without_initializing_database(self):
        with tempfile.TemporaryDirectory() as directory:
            report = {
                "release_version": "2.0.0", "ready": True,
                "checks_passed": 10, "checks_total": 10, "checks": [],
                "scope": "read-only local contract checks",
            }
            output = io.StringIO()
            with patch("evo.release.run_release_check", return_value=report):
                with redirect_stdout(output):
                    result = main(["--home", directory, "release-check"])
            self.assertEqual(result, 0)
            self.assertTrue(json.loads(output.getvalue())["ready"])
            self.assertFalse((Path(directory) / "evo.sqlite3").exists())

    def test_release_check_returns_nonzero_when_any_contract_fails(self):
        report = {"release_version": "2.0.0", "ready": False, "checks": []}
        with patch("evo.release.run_release_check", return_value=report):
            with redirect_stdout(io.StringIO()):
                result = main(["release-check"])
        self.assertEqual(result, 1)


if __name__ == "__main__":
    unittest.main()
