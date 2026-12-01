import test from 'node:test';
import assert from 'node:assert/strict';
import { explainPlaybackEvidence, summarizePresentationSamples }
  from '../custom/overlays/src/lib/playback-performance-evidence.mjs';

const base = { decodedTotal: 1800, decodedDropped: 700,
  foregroundSeconds: 31, presentedCallbacks: 850, bufferingEvents: 0,
  hiddenSeconds: 0, callbackSupported: true };

test('high browser drop rate with no stalls is only a local performance hypothesis', () => {
  const msg = explainPlaybackEvidence(base);
  assert.match(msg, /本机解码和渲染负载/);
  assert.doesNotMatch(msg, /网络故障|硬件解码已关闭|确定/);
});

test('hidden tab receives distinct visibility warning before making performance claim', () => {
  assert.match(explainPlaybackEvidence({...base, hiddenSeconds: 5}), /后台/);
});

test('with buffering, describe both routes without blaming the network', () => {
  assert.match(explainPlaybackEvidence({...base, bufferingEvents: 2}), /缓冲事件/);
});

test('short and missing samples remain unknown, never zero-quality', () => {
  assert.match(explainPlaybackEvidence({...base, foregroundSeconds: 10}), /样本不足/);
  assert.match(explainPlaybackEvidence({...base, decodedTotal: null}), /样本不足/);
  assert.match(explainPlaybackEvidence({...base, decodedTotal: 100}), /样本不足/);
  assert.match(explainPlaybackEvidence({...base, callbackSupported: false, presentedCallbacks: 0}), /本机/);
});

test('presentation callbacks are rate-limited by observed foreground time', () => {
  assert.equal(summarizePresentationSamples(360, 12).callbackRate, 30);
  assert.equal(summarizePresentationSamples(360, 4).callbackRate, null);
  assert.equal(summarizePresentationSamples(0, 0).callbackRate, null);
  assert.equal(summarizePresentationSamples(900, 30).hasEnoughTime, true);
});
