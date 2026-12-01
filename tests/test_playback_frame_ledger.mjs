import assert from 'node:assert/strict';
import test from 'node:test';
import { emptyFrameLedger, observeFrameCounter } from '../custom/overlays/src/lib/playback-frame-ledger.mjs';

const observe = (ledger, total, dropped, seconds) =>
  observeFrameCounter(ledger, total, dropped, seconds);

test('72-second 60-fps trace reconciles all observed frames and rolling subset', () => {
  let l = emptyFrameLedger();
  let total = 1800; // Browser had rendered frames before panel mounted.
  let dropped = 100;
  l = observe(l, total, dropped, 0);
  for (let second = 1; second <= 72; second++) {
    total += 60;
    dropped += second <= 10 ? 12 : 6;
    l = observe(l, total, dropped, second);
    assert.equal(l.observedFrames, l.startupFrames + l.stableFrames);
    assert.equal(l.observedDropped, l.startupDropped + l.stableDropped);
    assert.ok(l.rollingFrames <= l.observedFrames);
  }
  assert.equal(l.observedFrames, 4320);
  assert.equal(l.startupFrames, 600);
  assert.equal(l.stableFrames, 3720);
  assert.equal(l.rollingFrames, 1800);
  assert.equal(l.rollingSeconds, 30);
  assert.equal(l.observedDropped, 120 + 62 * 6);
  assert.equal(l.resets, 0);
  // The raw browser counter is intentionally not the observation ledger total.
  assert.notEqual(total, l.observedFrames);
});

test('short ten-second MP4 yields no stable-phase frame counts', () => {
  let l = observe(emptyFrameLedger(), 0, 0, 0);
  for (let t = 1; t <= 10; t++) l = observe(l, t * 30, t * 2, t);
  assert.equal(l.startupFrames, 300);
  assert.equal(l.stableFrames, 0);
  assert.equal(l.observedDropped, 20);
});

test('counter reset re-baselines without negative or fabricated frame totals', () => {
  let l = observe(emptyFrameLedger(), 100, 10, 0);
  l = observe(l, 200, 20, 1);
  l = observe(l, 10, 1, 2);
  assert.equal(l.resets, 1);
  assert.equal(l.observedFrames, 100);
  l = observe(l, 50, 4, 3);
  assert.equal(l.observedFrames, 140);
  assert.equal(l.observedDropped, 13);
  assert.equal(l.startupFrames + l.stableFrames, 140);
});

test('unknown sample creates an explicit gap rather than joining non-adjacent counters', () => {
  let l = observe(emptyFrameLedger(), 0, 0, 0);
  l = observe(l, 60, 3, 1);
  l = observe(l, null, null, 2);
  assert.equal(l.gaps, 1);
  l = observe(l, 180, 9, 3);
  assert.equal(l.observedFrames, 60);
  l = observe(l, 240, 12, 4);
  assert.equal(l.observedFrames, 120);
  assert.equal(l.observedDropped, 6);
});

test('pause and re-sampled identical reading never double count', () => {
  let l = observe(emptyFrameLedger(), 0, 0, 0);
  l = observe(l, 30, 1, 1);
  l = observe(l, 30, 1, 1);
  l = observe(l, 30, 1, 1);
  assert.equal(l.observedFrames, 30);
  assert.equal(l.observedDropped, 1);
});

test('invalid dropped greater than total is rejected, never used as baseline', () => {
  let l = observe(emptyFrameLedger(), 0, 0, 0);
  l = observe(l, 60, 10, 1);
  l = observe(l, 80, 100, 2);
  assert.equal(l.gaps, 1);
  assert.equal(l.observedFrames, 60);
  l = observe(l, 120, 12, 3);
  assert.equal(l.observedFrames, 60);
});
