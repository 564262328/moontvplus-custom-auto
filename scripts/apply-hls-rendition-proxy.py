#!/usr/bin/env python3
"""Repair HLS alternate rendition URLs in the source-isolated V2.1 preview.

The upstream proxy rewrites ordinary variant playlists, key/map URLs, but not
URI="..." attributes in EXT-X-MEDIA and I-FRAME-STREAM-INF tags. Those relative
audio/subtitle URLs resolve against /api/proxy/vod/ and return Next.js 404.
Fail closed if the pinned upstream structure changes.
"""
from pathlib import Path
import sys

ANCHOR = """    // 处理 EXT-X-MAP 标签中的 URI
    if (line.startsWith('#EXT-X-MAP:')) {"""
PATCH = """    // Alternate AUDIO/SUBTITLES renditions and I-frame playlists store
    // URLs inside URI attributes, not on a following line. Leaving them
    // relative sends browsers to /api/proxy/vod/a1/prog_index.m3u8 (404).
    if (line.startsWith('#EXT-X-MEDIA:') ||
        line.startsWith('#EXT-X-I-FRAME-STREAM-INF:')) {
      line = rewriteRenditionUri(line, baseUrl, proxyBase, source);
    }

""" + ANCHOR

HELPER_ANCHOR = """function rewriteMapUri(line: string, baseUrl: string, proxyBase: string, source: string) {"""
HELPER = """function rewriteRenditionUri(line: string, baseUrl: string, proxyBase: string, source: string) {
  const uriMatch = line.match(/\\bURI="([^"]+)"/);
  if (!uriMatch) return line;
  const absoluteUrl = resolveUrl(baseUrl, uriMatch[1]);
  // Use the same validated authenticated route as normal HLS child playlists.
  // Never proxy through a new unauthenticated endpoint.
  const proxyUrl = `${proxyBase}/m3u8?url=${encodeURIComponent(absoluteUrl)}&source=${encodeURIComponent(source)}`;
  return line.replace(uriMatch[0], `URI="${proxyUrl}"`);
}

""" + HELPER_ANCHOR

def replace_once(text: str, old: str, new: str, description: str) -> str:
    count = text.count(old)
    if count != 1:
        raise ValueError(f"{description}: expected exactly 1 anchor, got {count}")
    return text.replace(old, new, 1)

def apply(text: str) -> str:
    if 'function rewriteRenditionUri(' in text:
        if PATCH in text and HELPER in text:
            return text
        raise ValueError("partial or conflicting HLS rendition patch")
    text = replace_once(text, ANCHOR, PATCH, "HLS playlist attribute handling")
    text = replace_once(text, HELPER_ANCHOR, HELPER, "HLS helper insertion")
    return text

def main():
    if len(sys.argv) != 2:
        raise ValueError("usage: apply-hls-rendition-proxy.py <path-to-m3u8-route.ts>")
    path = Path(sys.argv[1])
    source = path.read_text(encoding="utf-8")
    result = apply(source)
    if result != source:
        path.write_text(result, encoding="utf-8")
    print("HLS alternate rendition URLs now use authenticated proxy child playlist route")

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        print("ERROR:", error, file=sys.stderr)
        raise SystemExit(1)
