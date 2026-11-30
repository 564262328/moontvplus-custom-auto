#!/usr/bin/env python3
"""Guard CMS fixture detail IDs and playback adapter against regression."""
import importlib.util
import json
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlencode
import unittest
import threading

ROOT = Path(__file__).resolve().parents[1]
def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

fixture = load_module('cms_fixture', ROOT / 'nas' / 'moontv-preview-cms-fixture.py')
mp4 = load_module('cms_mp4', ROOT / 'scripts' / 'apply-cms-mp4-support.py')

class CmsFixtureDetailTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = fixture.ThreadingHTTPServer(('127.0.0.1', 0), fixture.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
    def request(self, params):
        with urlopen('http://127.0.0.1:%d/api.php?%s' % (
            self.server.server_address[1], urlencode(params)), timeout=2) as response:
            return json.load(response)
    def test_detail_returns_exact_requested_id(self):
        for item_id, title in [('blender-bbb', 'Big Buck Bunny'), ('apple-bipbop', 'Apple HLS')]:
            data = self.request({'ac': 'videolist', 'ids': item_id})
            self.assertEqual(len(data['list']), 1)
            self.assertEqual(data['list'][0]['vod_id'], item_id)
            self.assertIn(title, data['list'][0]['vod_name'])
    def test_unknown_id_does_not_return_first_title(self):
        self.assertEqual(self.request({'ac': 'videolist', 'ids': 'unknown'})['list'], [])
    def test_search_still_matches_expected_title(self):
        self.assertEqual(self.request({'ac': 'videolist', 'wd': 'Big Buck Bunny'})['list'][0]['vod_id'], 'blender-bbb')
    def test_mp4_adapter_accepts_hls_and_mp4_predicates(self):
        fixture_code = (ROOT / 'scripts' / 'apply-search-coverage.py').read_text()
        self.assertIn("episodeTitleUrl[1]", fixture_code)
        sample = (mp4.OLD + 'episodeTitleUrl[1])\n') * 3
        patched = mp4.apply(sample)
        self.assertEqual(patched.count(mp4.NEW), 3)
        self.assertEqual(mp4.apply(patched), patched)
        with self.assertRaises(ValueError):
            mp4.apply('unknown structure')
    def test_preview_guard_disables_poisoned_session_cache(self):
        guard = (ROOT / 'scripts' / 'apply-cms-detail-guard.py').read_text()
        self.assertIn("currentSource !== 'preview_cms_test'", guard)
        self.assertIn("cache: 'no-store'", guard)
        self.assertIn("CMS 详情 ID 不匹配", guard)
        self.assertIn("private, no-store, max-age=0", guard)

if __name__ == '__main__':
    unittest.main()
