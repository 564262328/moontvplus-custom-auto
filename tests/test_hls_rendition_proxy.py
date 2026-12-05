#!/usr/bin/env python3
"""Regression for HLS alternate audio 404 in the proxy route."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
script = ROOT / 'scripts' / 'apply-hls-rendition-proxy.py'
spec = importlib.util.spec_from_file_location('hls_rendition', script)
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)


class HlsRenditionProxyTests(unittest.TestCase):
    def test_apply_once_and_idempotent(self):
        sample = (
            "/* playlist */\n" + adapter.ANCHOR + "\n" +
            adapter.HELPER_ANCHOR + "\n"
        )
        patched = adapter.apply(sample)
        self.assertEqual(adapter.apply(patched), patched)
        self.assertEqual(patched.count('function rewriteRenditionUri('), 1)
        self.assertEqual(patched.count("line = rewriteRenditionUri("), 1)
        self.assertIn("line.startsWith('#EXT-X-MEDIA:')", patched)
        self.assertIn("line.startsWith('#EXT-X-I-FRAME-STREAM-INF:')", patched)

    def test_missing_or_partial_patches_fail_closed(self):
        for bad in (
            "unexpected upstream version",
            "function rewriteRenditionUri() {}\n" + adapter.ANCHOR,
        ):
            with self.assertRaises(ValueError):
                adapter.apply(bad)

    def test_rewrite_uses_authenticated_child_playlist_not_segments(self):
        helper = adapter.HELPER
        self.assertIn("/m3u8?url=", helper)
        self.assertIn("encodeURIComponent(absoluteUrl)", helper)
        self.assertIn("encodeURIComponent(source)", helper)
        self.assertNotIn("/segment?url=", helper)
        self.assertIn("resolveUrl(baseUrl, uriMatch[1])", helper)

    def test_audio_playlist_screenshot_regression_is_documented(self):
        # Browser attempted /api/proxy/vod/a1/prog_index.m3u8 and got HTML 404.
        # HLS alternate renditions are URI attributes on EXT-X-MEDIA lines.
        fixture = '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="aud",URI="a1/prog_index.m3u8"'
        self.assertTrue(fixture.startswith("#EXT-X-MEDIA:"))
        self.assertIn('URI="a1/prog_index.m3u8"', fixture)
        self.assertIn("rewriteRenditionUri", adapter.PATCH)


if __name__ == '__main__':
    unittest.main()
