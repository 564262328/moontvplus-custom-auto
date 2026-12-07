import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / "scripts/apply-adult-search-isolation.py"
spec = importlib.util.spec_from_file_location("isolation", path)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

class SearchIsolationTests(unittest.TestCase):
    def fixture(self, n):
        return "\n".join([guard.OLD, guard.CATEGORY, guard.WORD] * n)

    def test_http_private_cache_and_category_normalization(self):
        original = self.fixture(1) + "\n" + "\n".join([guard.CACHE] * 2)
        result = guard.transform(original, 1)
        self.assertIn(guard.GUARD, result)
        self.assertIn(guard.CATEGORY_NEW, result)
        self.assertIn(guard.WORD_NEW, result)
        self.assertEqual(result.count(guard.PRIVATE), 2)
        self.assertNotIn(guard.CACHE, result)
        self.assertEqual(guard.transform(result, 1), result)

    def test_streaming_all_three_paths_and_private_cache(self):
        original = self.fixture(3) + "\n'Cache-Control': 'no-cache',"
        result = guard.transform(original, 3, True)
        self.assertEqual(result.count(guard.GUARD), 3)
        self.assertEqual(result.count(guard.WORD_NEW), 3)
        self.assertIn("'Cache-Control': 'private, no-store, max-age=0',", result)
        self.assertEqual(guard.transform(result, 3, True), result)

    def test_anchor_drift_rejected(self):
        with self.assertRaises(ValueError):
            guard.transform(self.fixture(2), 3, True)
