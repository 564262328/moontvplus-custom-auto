#!/usr/bin/env python3
"""Insert a read-only video-quality status panel in preview playback only.

This script runs after all other player adapters. Anchors fail closed on changes.
"""
from pathlib import Path
import sys

IMPORT_ANCHOR = "import VideoCard from '@/components/VideoCard';"
IMPORT_LINE = "import PlaybackQualityPanel from '@/components/PlaybackQualityPanel';"
JSX_ANCHOR = """              {/* 第三方应用打开按钮 - 观影室同步状态下隐藏 */}"""
JSX = """              {/* 播放画质：浏览器解码尺寸 + HLS 选中档位的源声明信息 */}
              <PlaybackQualityPanel
                getVideo={() => (artPlayerRef.current?.video as HTMLVideoElement | null) || null}
                sourceUrl={videoUrl}
              />

"""

def apply(source: str) -> str:
    if source.count(IMPORT_ANCHOR) != 1 or source.count(JSX_ANCHOR) != 1:
        raise ValueError('player imports/layout anchors changed')
    if source.count(IMPORT_LINE) == 1 and source.count("data-playback-quality") == 0 and source.count("<PlaybackQualityPanel") == 1:
        return source
    if IMPORT_LINE in source or '<PlaybackQualityPanel' in source:
        raise ValueError('partial or duplicate quality panel patch')
    return source.replace(IMPORT_ANCHOR, IMPORT_ANCHOR + "\n" + IMPORT_LINE, 1).replace(JSX_ANCHOR, JSX + JSX_ANCHOR, 1)

def main():
    if len(sys.argv) != 2:
        raise ValueError('expected player file path')
    path = Path(sys.argv[1])
    before = path.read_text(encoding='utf-8')
    after = apply(before)
    if before != after:
        path.write_text(after, encoding='utf-8')
    print('Read-only playback quality panel installed')

if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        print('ERROR:', error, file=sys.stderr)
        raise SystemExit(1)
