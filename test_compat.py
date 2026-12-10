"""Offline regression checks for the installed Hermes plugin contract."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import tempfile
import os

spec = importlib.util.spec_from_file_location("compat_plugin", Path(__file__).with_name("__init__.py"), submodule_search_locations=[str(Path(__file__).parent)])
plugin = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = plugin
spec.loader.exec_module(plugin)

class CompatibilityTests(unittest.TestCase):
    def test_aggregate_metrics_persist_no_content(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            plugin._record(directory, "read_file", "ok", 25, "synthetic-sensitive-result")
            plugin._record(directory, "read_file", "ok", 50, "other-result")
            with sqlite3.connect(directory / "daily.sqlite3") as db:
                row = db.execute("SELECT calls, duration_sum_ms, duration_max_ms, output_bytes FROM daily").fetchone()
            self.assertEqual(row[:3], (2, 75, 50))
            self.assertEqual(row[3], len("synthetic-sensitive-resultother-result"))
            self.assertNotIn(b"synthetic-sensitive-result", (directory / "daily.sqlite3").read_bytes())
