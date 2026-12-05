import importlib.util
from pathlib import Path
import unittest
p = Path(__file__).resolve().parents[1] / "scripts/apply-play-error-isolation.py"
spec = importlib.util.spec_from_file_location("guard", p)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
class TestErrorIsolation(unittest.TestCase):
    def test_suppresses_unclassified_cards(self):
        src = "before " + guard.ANCHOR + " cards )} after"
        result = guard.transform(src)
        self.assertIn("{false && hasCompletedSearchRequest", result)
        self.assertNotIn(guard.ANCHOR, result)
        self.assertTrue(result.endswith("cards )} after"))
    def test_idempotent(self):
        result = guard.transform(guard.ANCHOR)
        self.assertEqual(guard.transform(result), result)
    def test_missing_or_duplicate_anchor_rejected(self):
        for src in ("", guard.ANCHOR * 2):
            with self.assertRaises(ValueError):
                guard.transform(src)
