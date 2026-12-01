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
};

const INITIAL: QualitySnapshot = {
  width: 0, height: 0, levelWidth: 0, levelHeight: 0,
  declaredBps: 0, activeLevel: -1, levelCount: 0, isHls: false,
};

type HlsLevel = { width?: number; height?: number; bitrate?: number };
type HlsAccess = { levels?: HlsLevel[]; currentLevel?: number };

export function readPlaybackQuality(
  video: HTMLVideoElement | null,
  sourceUrl: string
): QualitySnapshot {
  if (!video) return { ...INITIAL, isHls: /\.m3u8(?:$|[?#])/i.test(sourceUrl) };
  const hls = (video as HTMLVideoElement & { hls?: HlsAccess }).hls;
  const levels = Array.isArray(hls?.levels) ? hls.levels : [];
  const active = typeof hls?.currentLevel === 'number' ? hls.currentLevel : -1;
  const level = active >= 0 && active < levels.length ? levels[active] : null;
  return {
    width: Number.isFinite(video.videoWidth) ? video.videoWidth : 0,
    height: Number.isFinite(video.videoHeight) ? video.videoHeight : 0,
    levelWidth: level?.width || 0,
    levelHeight: level?.height || 0,
    declaredBps: level?.bitrate || 0,
    activeLevel: active,
    levelCount: levels.length,
    isHls: /\.m3u8(?:$|[?#])/i.test(sourceUrl) || levels.length > 0,
  };
}

export default function PlaybackQualityPanel({
  getVideo,
  sourceUrl,
}: {
  getVideo: () => HTMLVideoElement | null;
  sourceUrl: string;
}) {
  const [snapshot, setSnapshot] = useState<QualitySnapshot>(INITIAL);
  useEffect(() => {
    // The player may create/replace its video element after React renders.
    // Re-read it periodically, including on HLS auto-level changes.
    let alive = true;
    const refresh = () => {
      if (!alive) return;
      const next = readPlaybackQuality(getVideo(), sourceUrl);
      setSnapshot(old => JSON.stringify(old) === JSON.stringify(next) ? old : next);
    };
    setSnapshot({ ...INITIAL, isHls: /\.m3u8(?:$|[?#])/i.test(sourceUrl) });
    refresh();
    const timer = window.setInterval(refresh, 1200);
    return () => { alive = false; window.clearInterval(timer); };
    // sourceUrl is the playback identity; getVideo reads the latest instance.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sourceUrl]);

  const decoded = snapshot.width && snapshot.height
    ? `${snapshot.width} × ${snapshot.height}` : '待获取';
  const levelResolution = snapshot.levelWidth && snapshot.levelHeight
    ? `${snapshot.levelWidth} × ${snapshot.levelHeight}` : '未提供';
  const bandwidth = snapshot.declaredBps > 0
    ? `${(snapshot.declaredBps / 1_000_000).toFixed(2)} Mbps`
    : '未提供';

  return (
    <div
      data-playback-quality='v1'
      className='mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 rounded-lg border border-white/10 bg-black/25 px-3 py-2 text-xs text-gray-300'
      aria-label='播放画质信息'
    >
      <span className='font-semibold text-emerald-400'>画质检测</span>
      <span>解码画面：<strong className='text-gray-100'>{decoded}</strong></span>
      <span>格式：{snapshot.isHls ? 'HLS' : /\.mp4(?:$|[?#])/i.test(sourceUrl) ? 'MP4' : '其他/未知'}</span>
      {snapshot.isHls && (
        <>
          <span>HLS 当前档位：{snapshot.activeLevel >= 0 ? `${snapshot.activeLevel + 1}/${snapshot.levelCount}` : '自动/未获取'}</span>
          <span>档位声明分辨率：{levelResolution}</span>
          <span>档位声明带宽：{bandwidth}</span>
        </>
      )}
      <span className='text-gray-500'>仅展示解码尺寸和源声明信息；未测量实际网络吞吐或平均码率</span>
    </div>
  );
}
