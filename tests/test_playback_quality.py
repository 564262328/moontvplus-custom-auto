#!/usr/bin/env python3
"""Guard Phase 2.2 read-only quality reporting against inflated claims."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    'quality_patch', ROOT / 'scripts' / 'apply-playback-quality.py'
)
patch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(patch)

class QualityPanelTests(unittest.TestCase):
    def test_anchor_patch_idempotent(self):
        src = (
            patch.IMPORT_ANCHOR + "\n"
            + "<section>\n" + patch.JSX_ANCHOR + "\n</section>\n"
        )
        result = patch.apply(src)
        self.assertEqual(patch.apply(result), result)
        self.assertEqual(result.count("<PlaybackQualityPanel"), 1)
        self.assertEqual(result.count(patch.IMPORT_LINE), 1)

    def test_missing_anchor_fails_closed(self):
        with self.assertRaises(ValueError):
            patch.apply('changed upstream layout')

    def test_semantics_and_no_network_side_effects(self):
        ts = (ROOT / 'custom/overlays/src/components/PlaybackQualityPanel.tsx').read_text()
        self.assertIn('video.videoWidth', ts)
        self.assertIn('video.videoHeight', ts)
        self.assertIn('hls?.currentLevel', ts)
        self.assertIn('level?.bitrate', ts)
        self.assertIn('档位声明带宽', ts)
        self.assertIn('未测量实际网络吞吐或平均码率', ts)
        self.assertNotIn('fetch(', ts)
        self.assertNotIn('XMLHttpRequest', ts)
        self.assertNotIn('MediaRecorder', ts)
        self.assertNotIn('performance.getEntries', ts)

if __name__ == '__main__':
    unittest.main()
