export type FrameReading = { total: number; dropped: number; seconds: number };
export type FrameSample = { at: number; seconds: number; frames: number; dropped: number };
export type FrameLedger = {
  previous: FrameReading | null;
  startupFrames: number; startupDropped: number;
  stableFrames: number; stableDropped: number;
  observedFrames: number; observedDropped: number;
  rollingFrames: number; rollingDropped: number; rollingSeconds: number;
  resets: number; gaps: number; samples: FrameSample[];
};
export const STARTUP_SECONDS: number;
export const WINDOW_SECONDS: number;
export function emptyFrameLedger(): FrameLedger;
export function observeFrameCounter(
  state: FrameLedger, total: number | null, dropped: number | null, seconds: number,
): FrameLedger;
