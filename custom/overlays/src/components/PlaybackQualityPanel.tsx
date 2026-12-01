'use client';

import { useEffect, useState } from 'react';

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
};

const INITIAL: QualitySnapshot = {
  width: 0, height: 0, levelWidth: 0, levelHeight: 0,
  declaredBps: 0, activeLevel: -1, levelCount: 0, isHls: false,
  droppedFrames: null, totalFrames: null,
};

const EMPTY_STATS: PlaybackStats = { stalls: 0, stallSeconds: 0, shifts: [] };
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
    const startAt = performance.now();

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
        attached = video;
        if (attached) {
          attached.addEventListener('waiting', beginStall);
          attached.addEventListener('stalled', beginStall);
          attached.addEventListener('playing', endStall);
          attached.addEventListener('canplay', endStall);
          attached.addEventListener('pause', endStall);
          attached.addEventListener('seeking', endStall);
          attached.addEventListener('ended', endStall);
        }
      }
      const next = readPlaybackQuality(video, sourceUrl);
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

  return (
    <details
      data-playback-quality='v2'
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
        <span className='ml-auto text-emerald-300'>查看详情 ▾</span>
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
        <div>浏览器报告丢帧：{snapshot.droppedFrames ?? '不可用'}</div>
        <div>浏览器报告总帧：{snapshot.totalFrames ?? '不可用'}</div>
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
        仅显示解码尺寸、源声明信息及浏览器可用的播放统计；
        缓冲统计为本面板观察期间的近似值。未测量实际网络吞吐或平均码率。
      </p>
    </details>
  );
}
