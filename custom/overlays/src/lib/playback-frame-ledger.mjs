// A single accounting ledger for observed browser frame counter intervals.
// No browser, storage, network or player side effects.
export const STARTUP_SECONDS = 10;
export const WINDOW_SECONDS = 30;

/** @returns {import('./playback-frame-ledger.mjs').FrameLedger} */
export function emptyFrameLedger() {
  return {
    previous: null,
    startupFrames: 0, startupDropped: 0,
    stableFrames: 0, stableDropped: 0,
    observedFrames: 0, observedDropped: 0,
    rollingFrames: 0, rollingDropped: 0, rollingSeconds: 0,
    resets: 0, gaps: 0, samples: [],
  };
}

/**
 * Only intervals bounded by two valid frame counter observations contribute.
 * The startup/stable categories partition the SAME observed interval ledger.
 * A browser counter reset cannot erase earlier observed samples.
 * @param {import('./playback-frame-ledger.mjs').FrameLedger} state
 * @param {number|null} total
 * @param {number|null} dropped
 * @param {number} seconds  Accumulated playback time, excluding paused time.
 * @returns {import('./playback-frame-ledger.mjs').FrameLedger}
 */
export function observeFrameCounter(state, total, dropped, seconds) {
  const valid = Number.isSafeInteger(total) && Number.isSafeInteger(dropped)
    && total >= 0 && dropped >= 0 && dropped <= total;
  let next = { ...state, samples: state.samples };
  if (!valid || !Number.isFinite(seconds) || seconds < 0) {
    // Do not join an unknown interval to a later sample.
    return { ...next, previous: null, gaps: state.gaps + 1 };
  }

  const reading = { total, dropped, seconds };
  const before = state.previous;
  if (!before) {
    return { ...next, previous: reading };
  }

  const frames = total - before.total;
  const lost = dropped - before.dropped;
  if (frames < 0 || lost < 0 || lost > frames || seconds < before.seconds) {
    return { ...next, previous: reading, resets: state.resets + 1 };
  }

  next.previous = reading;
  if (frames > 0) {
    const startup = seconds <= STARTUP_SECONDS;
    // Boundary crossings are assigned to the ending time (sampling accuracy).
    next = {
      ...next,
      observedFrames: state.observedFrames + frames,
      observedDropped: state.observedDropped + lost,
      startupFrames: state.startupFrames + (startup ? frames : 0),
      startupDropped: state.startupDropped + (startup ? lost : 0),
      stableFrames: state.stableFrames + (startup ? 0 : frames),
      stableDropped: state.stableDropped + (startup ? 0 : lost),
      samples: [...state.samples, {
        at: seconds, seconds: Math.max(0, seconds - before.seconds),
        frames, dropped: lost,
      }],
    };
  }

  const samples = next.samples.filter(s => s.at > seconds - WINDOW_SECONDS);
  const rollingFrames = samples.reduce((n, s) => n + s.frames, 0);
  const rollingDropped = samples.reduce((n, s) => n + s.dropped, 0);
  return {
    ...next,
    samples,
    rollingFrames,
    rollingDropped,
    rollingSeconds: Math.min(WINDOW_SECONDS,
      samples.reduce((n, s) => n + s.seconds, 0)),
  };
}
