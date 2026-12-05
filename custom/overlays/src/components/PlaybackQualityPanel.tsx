'use client';

import { useEffect, useState } from 'react';
import { emptyFrameLedger, observeFrameCounter } from '@/lib/playback-frame-ledger.mjs';
import { explainPlaybackEvidence, summarizePresentationSamples } from '@/lib/playback-performance-evidence.mjs';

type QualitySnapshot = {
  width: number;
  height: number;
  levelWidth: number;
  levelHeight: number;
  declaredBps: number;
  activeLevel: number;
  levelCount: number;
  isHls: boolean;
  droppedFrames: number | null;
  totalFrames: number | null;
};

type QualityShift = {
  atSeconds: number;
  label: string;
};

type PlaybackStats = {
  stalls: number;
  stallSeconds: number;
  shifts: QualityShift[];
  playbackSeconds: number;
  newDroppedFrames: number | null;
  newTotalFrames: number | null;
  frameCounterResets: number;
  samplingGaps: number;
  foregroundSeconds: number;
  hiddenSeconds: number;
  presentedCallbacks: number;
  callbackSupported: boolean;
  playbackRate: number;
  startupFrames: number;
  startupDropped: number;
  stableFrames: number;
  stableDropped: number;
  observedFrames: number;
  observedDropped: number;
  rollingFrames: number;
  rollingDropped: number;
  rollingSeconds: number;
};

const INITIAL: QualitySnapshot = {
  width: 0, height: 0, levelWidth: 0, levelHeight: 0,
  declaredBps: 0, activeLevel: -1, levelCount: 0, isHls: false,
  droppedFrames: null, totalFrames: null,
};

const EMPTY_STATS: PlaybackStats = {
  stalls: 0, stallSeconds: 0, shifts: [], playbackSeconds: 0,
  newDroppedFrames: null, newTotalFrames: null, frameCounterResets: 0,
  samplingGaps: 0, observedFrames: 0, observedDropped: 0,
  foregroundSeconds: 0, hiddenSeconds: 0,
  presentedCallbacks: 0, callbackSupported: false, playbackRate: 1,
  startupFrames: 0, startupDropped: 0, stableFrames: 0, stableDropped: 0,
  rollingFrames: 0, rollingDropped: 0, rollingSeconds: 0,
};

// Interpret samples as observations, not a definitive network/video diagnosis.
// A ten-second test clip is too short for a stability warning.
const MIN_ANALYSIS_SECONDS = 20;
const MIN_ANALYSIS_FRAMES = 300;
const REVIEW_DROP_RATE = 0.05;
const STARTUP_SECONDS = 10;
const ROLLING_SECONDS = 30;
type FrameSample = { at: number; frames: number; dropped: number };
export function recentFrameWindow(
  samples: FrameSample[],
  nowSeconds: number,
): { samples: FrameSample[]; frames: number; dropped: number; seconds: number } {
  const kept = samples.filter(sample => sample.at > nowSeconds - ROLLING_SECONDS);
  return {
    samples: kept,
    frames: kept.reduce((sum, sample) => sum + sample.frames, 0),
    dropped: kept.reduce((sum, sample) => sum + sample.dropped, 0),
    seconds: kept.length ? Math.min(ROLLING_SECONDS, nowSeconds - Math.min(...kept.map(x => x.at))) : 0,
  };
}

export function classifyObservedPlayback(
  frames: number | null,
  dropped: number | null,
  seconds: number,
): 'insufficient' | 'review' | 'observed' {
  if (frames === null || dropped === null ||
      frames < MIN_ANALYSIS_FRAMES || seconds < MIN_ANALYSIS_SECONDS) {
    return 'insufficient';
  }
  return dropped / Math.max(frames, 1) >= REVIEW_DROP_RATE ? 'review' : 'observed';
}

type FrameBaseline = { total: number; dropped: number };
export function computeFrameDelta(
  baseline: FrameBaseline | null,
  total: number | null,
  dropped: number | null
): { baseline: FrameBaseline | null; total: number | null; dropped: number | null; reset: boolean } {
  if (total === null || dropped === null || total < 0 || dropped < 0 || dropped > total) {
    return { baseline, total: null, dropped: null, reset: false };
  }
  if (!baseline || total < baseline.total || dropped < baseline.dropped) {
    return { baseline: { total, dropped }, total: 0, dropped: 0, reset: !!baseline };
  }
  const deltaTotal = total - baseline.total;
  const deltaDropped = dropped - baseline.dropped;
  if (deltaDropped > deltaTotal) {
    return { baseline: { total, dropped }, total: 0, dropped: 0, reset: true };
  }
  return { baseline, total: deltaTotal, dropped: deltaDropped, reset: false };
}
const MAX_SHIFTS = 8;

type HlsLevel = { width?: number; height?: number; bitrate?: number };
type HlsAccess = { levels?: HlsLevel[]; currentLevel?: number };

const isHlsUrl = (url: string) =>
  /\.m3u8(?:$|[?#])/i.test(url) ||
  url.includes('/api/proxy-m3u8') ||
  url.includes('/api/proxy/vod/m3u8');

export function readPlaybackQuality(
  video: HTMLVideoElement | null,
  sourceUrl: string
): QualitySnapshot {
  if (!video) return { ...INITIAL, isHls: isHlsUrl(sourceUrl) };
  const hls = (video as HTMLVideoElement & { hls?: HlsAccess }).hls;
  const levels = Array.isArray(hls?.levels) ? hls.levels : [];
  const active = typeof hls?.currentLevel === 'number' ? hls.currentLevel : -1;
  const level = active >= 0 && active < levels.length ? levels[active] : null;

  // This browser API reports decoded video frames, not network throughput.
  // Some browsers lack it: display "unavailable" rather than zero.
  let droppedFrames: number | null = null;
  let totalFrames: number | null = null;
  try {
    const q = video.getVideoPlaybackQuality?.();
    if (q) {
      droppedFrames = Number.isFinite(q.droppedVideoFrames) ? q.droppedVideoFrames : null;
      totalFrames = Number.isFinite(q.totalVideoFrames) ? q.totalVideoFrames : null;
    }
  } catch {
    // Browser may reject quality metrics for certain playback modes.
  }

  return {
    width: Number.isFinite(video.videoWidth) ? video.videoWidth : 0,
    height: Number.isFinite(video.videoHeight) ? video.videoHeight : 0,
    levelWidth: level?.width || 0,
    levelHeight: level?.height || 0,
    declaredBps: level?.bitrate || 0,
    activeLevel: active,
    levelCount: levels.length,
    isHls: isHlsUrl(sourceUrl) || levels.length > 0,
    droppedFrames,
    totalFrames,
  };
}

const levelLabel = (s: QualitySnapshot) => {
  const dims = s.levelWidth && s.levelHeight ? `${s.levelWidth}×${s.levelHeight}` : '未知分辨率';
  return `档位 ${s.activeLevel + 1}/${s.levelCount} · ${dims}`;
};

export default function PlaybackQualityPanel({
  getVideo,
  sourceUrl,
}: {
  getVideo: () => HTMLVideoElement | null;
  sourceUrl: string;
}) {
  const [snapshot, setSnapshot] = useState<QualitySnapshot>(INITIAL);
  const [stats, setStats] = useState<PlaybackStats>(EMPTY_STATS);

  useEffect(() => {
    let alive = true;
    let attached: HTMLVideoElement | null = null;
    let stalledAt: number | null = null;
    let lastLevel = -1;
    let ledger = emptyFrameLedger();
    let previousRefresh = performance.now();
    let sampledPlaybackMs = 0;
    let foregroundMs = 0;
    let hiddenMs = 0;
    let presentedCallbacks = 0;
    let callbackHandle: number | null = null;
    let callbackVideo: HTMLVideoElement | null = null;
    const startAt = performance.now();

    const stopPresentation = () => {
      if (callbackHandle !== null && callbackVideo?.cancelVideoFrameCallback) {
        callbackVideo.cancelVideoFrameCallback(callbackHandle);
      }
      callbackHandle = null;
      callbackVideo = null;
    };
    const startPresentation = (video: HTMLVideoElement) => {
      stopPresentation();
      if (!video.requestVideoFrameCallback) return;
      callbackVideo = video;
      const countPresented = () => {
        if (!alive || callbackVideo !== video) return;
        // This is a presentation callback, not source FPS or decoder throughput.
        if (!video.paused && !video.seeking && document.visibilityState === 'visible') {
          presentedCallbacks += 1;
        }
        callbackHandle = video.requestVideoFrameCallback(countPresented);
      };
      callbackHandle = video.requestVideoFrameCallback(countPresented);
    };

    const beginStall = () => {
      // Do not count seek or pause as network buffering.
      if (attached && !attached.paused && !attached.seeking && stalledAt === null) {
        stalledAt = performance.now();
        setStats(old => ({ ...old, stalls: old.stalls + 1 }));
      }
    };
    const endStall = () => {
      if (stalledAt === null) return;
      const elapsed = Math.max(0, performance.now() - stalledAt) / 1000;
      stalledAt = null;
      if (alive) setStats(old => ({ ...old, stallSeconds: old.stallSeconds + elapsed }));
    };
    const detach = () => {
      if (!attached) return;
      stopPresentation();
      attached.removeEventListener('waiting', beginStall);
      attached.removeEventListener('stalled', beginStall);
      attached.removeEventListener('playing', endStall);
      attached.removeEventListener('canplay', endStall);
      attached.removeEventListener('pause', endStall);
      attached.removeEventListener('seeking', endStall);
      attached.removeEventListener('ended', endStall);
      endStall();
      attached = null;
      lastLevel = -1;
    };
    const refresh = () => {
      if (!alive) return;
      const video = getVideo();
      if (video !== attached) {
        detach();
        ledger = emptyFrameLedger();
        sampledPlaybackMs = 0;
        foregroundMs = 0;
        hiddenMs = 0;
        presentedCallbacks = 0;
        previousRefresh = performance.now();
        setStats(old => ({
          ...old, newDroppedFrames: null, newTotalFrames: null,
          playbackSeconds: 0, startupFrames: 0, startupDropped: 0,
          stableFrames: 0, stableDropped: 0, rollingFrames: 0,
          rollingDropped: 0, rollingSeconds: 0, frameCounterResets: 0,
          samplingGaps: 0, observedFrames: 0, observedDropped: 0,
  foregroundSeconds: 0, hiddenSeconds: 0,
  presentedCallbacks: 0, callbackSupported: false, playbackRate: 1,
        }));
        attached = video;
        if (attached) {
          startPresentation(attached);
          attached.addEventListener('waiting', beginStall);
          attached.addEventListener('stalled', beginStall);
          attached.addEventListener('playing', endStall);
          attached.addEventListener('canplay', endStall);
          attached.addEventListener('pause', endStall);
          attached.addEventListener('seeking', endStall);
          attached.addEventListener('ended', endStall);
        }
      }
      const now = performance.now();
      // Count observed playing time, not paused time or time seeking.
      if (video && !video.paused && !video.seeking && !video.ended &&
          video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA) {
        const elapsed = Math.max(0, now - previousRefresh);
        sampledPlaybackMs += elapsed;
        if (document.visibilityState === 'visible') foregroundMs += elapsed;
        else hiddenMs += elapsed;
      }
      previousRefresh = now;

      const next = readPlaybackQuality(video, sourceUrl);
      const playedSeconds = sampledPlaybackMs / 1000;
      ledger = observeFrameCounter(
        ledger, next.totalFrames, next.droppedFrames, playedSeconds
      );
      // V4.1: all observed frame counts originate in ONE ledger.
      // Browser raw cumulative counts may include frames before observation.
      setStats(old => ({
        ...old,
        playbackSeconds: Math.round(playedSeconds),
        foregroundSeconds: Math.round(foregroundMs / 1000),
        hiddenSeconds: Math.round(hiddenMs / 1000),
        presentedCallbacks,
        callbackSupported: !!video?.requestVideoFrameCallback,
        playbackRate: video?.playbackRate ?? 1,
        newTotalFrames: ledger.observedFrames,
        newDroppedFrames: ledger.observedDropped,
        frameCounterResets: ledger.resets,
        samplingGaps: ledger.gaps,
        startupFrames: ledger.startupFrames,
        startupDropped: ledger.startupDropped,
        stableFrames: ledger.stableFrames,
        stableDropped: ledger.stableDropped,
        observedFrames: ledger.observedFrames,
        observedDropped: ledger.observedDropped,
        rollingFrames: ledger.rollingFrames,
        rollingDropped: ledger.rollingDropped,
        rollingSeconds: ledger.rollingSeconds,
      }));
      setSnapshot(old =>
        JSON.stringify(old) === JSON.stringify(next) ? old : next
      );
      // Initial level is a baseline, not a "switch". Ignore unavailable (-1).
      if (next.activeLevel >= 0 && next.levelCount > 0) {
        if (lastLevel >= 0 && lastLevel !== next.activeLevel) {
          const shift = {
            atSeconds: Math.round((performance.now() - startAt) / 1000),
            label: levelLabel(next),
          };
          setStats(old => ({
            ...old,
            shifts: [...old.shifts, shift].slice(-MAX_SHIFTS),
          }));
        }
        lastLevel = next.activeLevel;
      }
    };
    setStats({ ...EMPTY_STATS, shifts: [] });
    setSnapshot({ ...INITIAL, isHls: isHlsUrl(sourceUrl) });
    refresh();
    const timer = window.setInterval(refresh, 1200);
    return () => {
      alive = false;
      window.clearInterval(timer);
      detach();
    };
    // getVideo intentionally reads the current Artplayer instance each tick.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sourceUrl]);

  const decoded = snapshot.width && snapshot.height
    ? `${snapshot.width} × ${snapshot.height}` : '待获取';
  const levelResolution = snapshot.levelWidth && snapshot.levelHeight
    ? `${snapshot.levelWidth} × ${snapshot.levelHeight}` : '未提供';
  const bandwidth = snapshot.declaredBps > 0
    ? `${(snapshot.declaredBps / 1_000_000).toFixed(2)} Mbps`
    : '未提供';
  const type = snapshot.isHls ? 'HLS'
    : /\.mp4(?:$|[?#])/i.test(sourceUrl) ? 'MP4' : '其他/未知';
  const deltaRate = stats.newTotalFrames && stats.newDroppedFrames !== null
    ? (100 * stats.newDroppedFrames / stats.newTotalFrames).toFixed(1) + '%'
    : '样本不足';
  const rollingRate = stats.rollingFrames > 0
    ? (100 * stats.rollingDropped / stats.rollingFrames).toFixed(1) + '%'
    : '样本不足';
  const startupRate = stats.startupFrames > 0
    ? (100 * stats.startupDropped / stats.startupFrames).toFixed(1) + '%'
    : '样本不足';
  const stableRate = stats.stableFrames > 0
    ? (100 * stats.stableDropped / stats.stableFrames).toFixed(1) + '%'
    : '样本不足';
  const analysis = classifyObservedPlayback(
    stats.rollingFrames, stats.rollingDropped, stats.rollingSeconds
  );
  const presentation = summarizePresentationSamples(
    stats.presentedCallbacks, stats.foregroundSeconds
  );
  const evidence = explainPlaybackEvidence({
    decodedTotal: stats.observedFrames,
    decodedDropped: stats.observedDropped,
    foregroundSeconds: stats.foregroundSeconds,
    hiddenSeconds: stats.hiddenSeconds,
    presentedCallbacks: stats.presentedCallbacks,
    callbackSupported: stats.callbackSupported,
    bufferingEvents: stats.stalls,
  });
  const interpretation = analysis === 'insufficient'
    ? '观察时间或新增帧数不足，暂不判断流畅度'
    : analysis === 'review'
      ? '观察期间丢帧比例偏高，建议结合设备负载和实际卡顿进一步排查'
      : '观察期间未触发丢帧比例提示，不代表视频质量已获认证';

  return (
    <details
      data-playback-quality='v5'
      className='mt-2 rounded-lg border border-white/10 bg-black/25 px-3 py-2 text-xs text-gray-300'
    >
      <summary className='flex cursor-pointer list-none flex-wrap items-center gap-x-3 gap-y-1'>
        <span className='font-semibold text-emerald-400'>画质检测</span>
        <span>解码画面：<strong className='text-gray-100'>{decoded}</strong></span>
        <span>格式：{type}</span>
        {snapshot.isHls && (
          <span>HLS 档位：{snapshot.activeLevel >= 0
            ? `${snapshot.activeLevel + 1}/${snapshot.levelCount}`
            : '自动/未获取'}</span>
        )}
        <span className='ml-auto text-emerald-300'><span className='quality-expand-label'>查看详情 ▾</span><span className='quality-collapse-label'>收起详情 ▴</span></span>
      </summary>
      <div className='mt-3 grid gap-2 border-t border-white/10 pt-3 sm:grid-cols-2'>
        <div>实际解码画面：<strong className='text-gray-100'>{decoded}</strong></div>
        <div>播放格式：{type}</div>
        {snapshot.isHls && (
          <>
            <div>档位声明分辨率：{levelResolution}</div>
            <div>档位声明带宽：{bandwidth}</div>
            <div>本次档位变化：{stats.shifts.length} 次（仅记录已观察到的变化）</div>
          </>
        )}
        <div>缓冲事件：{stats.stalls} 次</div>
        <div>已结束缓冲累计：{stats.stallSeconds.toFixed(1)} 秒</div>
        <div>浏览器累计丢帧：{snapshot.droppedFrames ?? '不可用'}</div>
        <div>浏览器累计总帧：{snapshot.totalFrames ?? '不可用'}</div>
        <div>本次观察新增丢帧：{stats.newDroppedFrames ?? '不可用'}</div>
        <div>本次观察新增总帧：{stats.newTotalFrames ?? '不可用'}</div>
        <div>已分类观察总帧：{stats.startupFrames + stats.stableFrames}（启动期＋稳定期）</div>
        <div>已分类观察丢帧：{stats.startupDropped + stats.stableDropped}</div>
        <div>新增丢帧比例：{deltaRate}</div>
        <div>观察到的播放时长：{stats.playbackSeconds} 秒</div>
        <div>启动期丢帧（前约 10 秒）：{stats.startupDropped}/{stats.startupFrames} · {startupRate}</div>
        <div>稳定期丢帧（10 秒后）：{stats.stableDropped}/{stats.stableFrames} · {stableRate}</div>
        <div>最近 30 秒新增丢帧：{stats.rollingDropped}/{stats.rollingFrames} · {rollingRate}</div>
        <div>滚动窗口覆盖观察：约 {stats.rollingSeconds.toFixed(1)} 秒</div>
        <div>前台播放观察：约 {stats.foregroundSeconds} 秒</div>
        <div>后台播放观察：约 {stats.hiddenSeconds} 秒</div>
        <div>播放倍速：{stats.playbackRate.toFixed(2)}×</div>
        <div>画面呈现回调：{stats.callbackSupported ? stats.presentedCallbacks : '浏览器不支持'}</div>
        <div>前台画面呈现回调频率：{presentation.callbackRate === null ? '样本不足' : presentation.callbackRate.toFixed(1) + ' 次/秒'}</div>
        <div className='sm:col-span-2 text-gray-400' role='status'>播放性能诊断：{evidence}</div>
        {stats.frameCounterResets > 0 && (
          <div>帧计数器重置：{stats.frameCounterResets} 次（重新建立基线，保留此前已观察区间）</div>
        )}
        {stats.samplingGaps > 0 && (
          <div>不可用采样：{stats.samplingGaps} 次（不跨缺口推算帧数）</div>
        )}
        <div className='sm:col-span-2 text-gray-400' role='status'>
          最近窗口观察结论：{interpretation}
        </div>
      </div>
      {snapshot.isHls && (
        <div className='mt-2 border-t border-white/10 pt-2'>
          <div className='font-medium text-gray-200'>近期档位切换（最多 8 条）</div>
          {stats.shifts.length
            ? <ul className='mt-1 space-y-1'>{stats.shifts.map((shift, i) =>
                <li key={i}>进入后约 {shift.atSeconds} 秒：{shift.label}</li>
              )}</ul>
            : <p className='mt-1 text-gray-500'>尚未观察到档位变化</p>}
        </div>
      )}
      <p className='mt-3 text-gray-500'>
        V5 在浏览器支持时读取 requestVideoFrameCallback 呈现回调；回调频率不是源视频 FPS，也无法单独证明硬件解码状态。
        页面在后台运行的时间另行标注，以免误判浏览器限频。V4.1 逐次帧采样采用同一账本：本次新增总帧＝启动期总帧＋稳定期总帧，
        本次新增丢帧也可与两阶段相加核对。浏览器原始累计值可能包含监测开始前的帧，因此不必等于本次观察值。
        最近 30 秒是上述观察数据的滑动子集，不应再与启动期、稳定期相加。
        统计窗口只包含实际采集的样本，不包含未播放或页面后台未采集的时间；每 1.2 秒采样可能漏掉快速切换。
        只有窗口观察至少 20 秒且新增帧数不少于 300 帧才给出参考提示。缓冲时长为近似值。
        未测量实际网络吞吐或平均码率，不能仅据此诊断网络质量。
      </p>
    </details>
  );
}
