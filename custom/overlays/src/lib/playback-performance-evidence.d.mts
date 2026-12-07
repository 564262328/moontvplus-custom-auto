export type PlaybackEvidence = {
  decodedTotal: number | null;
  decodedDropped: number | null;
  foregroundSeconds: number;
  presentedCallbacks: number;
  bufferingEvents: number;
  hiddenSeconds: number;
  callbackSupported: boolean;
};
export function explainPlaybackEvidence(input: PlaybackEvidence): string;
export function summarizePresentationSamples(samples: number, seconds: number): {
  callbackRate: number | null; hasEnoughTime: boolean;
};
