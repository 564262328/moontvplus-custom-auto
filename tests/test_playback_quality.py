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
        self.assertIn("data-playback-quality='v5'", ts)
        self.assertIn("getVideoPlaybackQuality", ts)
        self.assertIn("addEventListener('waiting'", ts)
        self.assertIn("addEventListener('playing'", ts)
        self.assertIn("MAX_SHIFTS = 8", ts)
        self.assertIn("切换", ts)
        self.assertIn("<details", ts)
        self.assertIn("<summary", ts)
        self.assertIn('computeFrameDelta(', ts)
        self.assertIn('classifyObservedPlayback(', ts)
        self.assertIn('MIN_ANALYSIS_SECONDS = 20', ts)
        self.assertIn('MIN_ANALYSIS_FRAMES = 300', ts)
        self.assertIn('frameCounterResets', ts)
        self.assertIn('本次观察新增丢帧', ts)
        self.assertIn('观察时间或新增帧数不足', ts)
        self.assertIn('浏览器累计丢帧', ts)
        self.assertIn('STARTUP_SECONDS = 10', ts)
        self.assertIn('ROLLING_SECONDS = 30', ts)
        self.assertIn('recentFrameWindow(', ts)
        self.assertIn('ledger = observeFrameCounter(', ts)
        self.assertIn('startupFrames: ledger.startupFrames', ts)
        self.assertIn('stableFrames: ledger.stableFrames', ts)
        self.assertIn('observedFrames: ledger.observedFrames', ts)
        self.assertIn('本次新增总帧＝启动期总帧＋稳定期总帧', ts)
        self.assertNotIn('previousTotals', ts)
        self.assertIn('启动期丢帧', ts)
        self.assertIn('稳定期丢帧', ts)
        self.assertIn('最近 30 秒新增丢帧', ts)
        self.assertIn('最近窗口观察结论', ts)
        self.assertIn('samplingGaps: ledger.gaps', ts)
        self.assertIn('已分类观察总帧', ts)
        self.assertIn('requestVideoFrameCallback', ts)
        self.assertIn('cancelVideoFrameCallback', ts)
        self.assertIn("document.visibilityState === 'visible'", ts)
        self.assertIn('前台播放观察', ts)
        self.assertIn('后台播放观察', ts)
        self.assertIn('播放性能诊断', ts)
        self.assertIn('summarizePresentationSamples', ts)
        self.assertIn('explainPlaybackEvidence', ts)

        self.assertIn('未测量实际网络吞吐或平均码率', ts)
        self.assertNotIn('fetch(', ts)
        self.assertNotIn('XMLHttpRequest', ts)
        self.assertNotIn('MediaRecorder', ts)
        self.assertNotIn('performance.getEntries', ts)
        self.assertNotIn('localStorage', ts)
        self.assertNotIn('sessionStorage', ts)

if __name__ == '__main__':
    unittest.main()
