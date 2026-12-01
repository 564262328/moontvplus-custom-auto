// Read-only browser presentation diagnostics. These metrics are corroborating
// observations, never proof of source bitrate, hardware decode or network loss.
export function explainPlaybackEvidence(input) {
  const { decodedTotal, decodedDropped, foregroundSeconds, presentedCallbacks,
    bufferingEvents, hiddenSeconds, callbackSupported } = input;
  const hasFrames = Number.isFinite(decodedTotal) && Number.isFinite(decodedDropped)
    && decodedTotal >= 300 && decodedDropped >= 0 && decodedDropped <= decodedTotal;
  const sampleReady = foregroundSeconds >= 20 && hasFrames;
  const dropRate = hasFrames ? decodedDropped / decodedTotal : null;
  if (!sampleReady) return '样本不足：需至少 20 秒前台播放且采集不少于 300 帧';
  if (hiddenSeconds > 2) return '页面曾在后台运行，丢帧统计可能受浏览器调度影响';
  if (dropRate < 0.05) return '浏览器帧丢失比例暂不高，仍以实际观感为准';
  if (bufferingEvents > 0) return '同时观察到缓冲事件，请分别检查媒体请求和设备播放负载';
  if (callbackSupported && presentedCallbacks < 1) {
    return '浏览器没有报告呈现回调，无法交叉验证丢帧';
  }
  return '浏览器报告较高丢帧，但未观察到缓冲；建议检查本机解码和渲染负载';
}

export function summarizePresentationSamples(samples, seconds) {
  const usableSeconds = Math.max(0, Number.isFinite(seconds) ? seconds : 0);
  const count = Math.max(0, Number.isFinite(samples) ? samples : 0);
  return {
    callbackRate: usableSeconds >= 5 ? count / usableSeconds : null,
    hasEnoughTime: usableSeconds >= 20,
  };
}
