#!/usr/bin/env python3
"""Prevent stale or mismatched CMS details from silently opening another title."""
from pathlib import Path
import sys

def replace_one(source, old, new, label):
    if new in source:
        return source
    n = source.count(old)
    if n != 1:
        raise ValueError(f"{label}: expected 1 anchor, got {n}")
    return source.replace(old, new, 1)

def apply(root):
    downstream = root / "src/lib/downstream.ts"
    detail = root / "src/app/api/source-detail/route.ts"
    player = root / "src/app/play/page.tsx"
    d, api, p = [f.read_text(encoding='utf-8') for f in (downstream, detail, player)]
    d = replace_one(d,
        """  const videoDetail = data.list[0];
  let episodes: string[] = [];
  let titles: string[] = [];

  if (videoDetail.vod_play_url) {""",
        """  // Never use a different title when a CMS incorrectly ignores the requested ID.
  const videoDetail = data.list.find((entry: any) => String(entry.vod_id) === String(id));
  if (!videoDetail) {
    throw new Error('CMS 详情 ID 不匹配，已阻止串片播放');
  }
  let episodes: string[] = [];
  let titles: string[] = [];

  if (videoDetail.vod_play_url) {""",
        "CMS detail ID guard")
    api = replace_one(api,
        """    const result = await getDetailFromApiV2(apiSite, id);

    // 添加 proxyMode 到返回结果""",
        """    const result = await getDetailFromApiV2(apiSite, id);
    if (String(result.id) !== String(id)) {
      throw new Error('影片详情 ID 不一致，已停止播放');
    }

    // 添加 proxyMode 到返回结果""",
        "API detail ID guard")
    api = replace_one(api,
        """    return NextResponse.json(resultWithProxy, {
      headers: {
        'Cache-Control': `public, max-age=${cacheTime}, s-maxage=${cacheTime}`,
        'CDN-Cache-Control': `public, s-maxage=${cacheTime}`,
        'Vercel-CDN-Cache-Control': `public, s-maxage=${cacheTime}`,
        'Netlify-Vary': 'query',
      },
    });""",
        """    return NextResponse.json(resultWithProxy, {
      headers: {
        // Per-user source entitlement and mutable CMS detail must not be
        // cached as public content, especially following an ID-mapping fix.
        'Cache-Control': 'private, no-store, max-age=0',
      },
    });""",
        "API private no-store")
    # Remove obsolete cacheTime binding only in this route if no longer used.
    api = replace_one(api,
        """    const cacheTime = await getCacheTime();

    return NextResponse.json(resultWithProxy""",
        """    return NextResponse.json(resultWithProxy""",
        "remove detail cacheTime")
    # getCacheTime may still be imported in the upstream module. Unused import
    # is not a fatal TS error but keep clean if it is referenced nowhere else.
    if api.count('getCacheTime') == 1:
        api = api.replace('getCacheTime, ', '')
        api = api.replace(', getCacheTime', '')
    p = replace_one(p,
        """        const detailResponse = await fetch(url);
        if (!detailResponse.ok) {""",
        """        const detailResponse = await fetch(url, { cache: 'no-store' });
        if (!detailResponse.ok) {""",
        "play detail fetch no-store")
    # This preview fixture previously returned the wrong title for blender-bbb.
    # Session search caches can preserve that bad result with a playable URL,
    # making initAll bypass the newly corrected detail API altogether.
    p = replace_one(p,
        """        if (cachedTarget?.episodes?.length) {
          detailData = cachedTarget;""",
        """        if (cachedTarget?.episodes?.length && currentSource !== 'preview_cms_test') {
          detailData = cachedTarget;""",
        "preview fixture cache bypass")

    for f, output in ((downstream,d),(detail,api),(player,p)):
        f.write_text(output, encoding='utf-8')

if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError('pass patched upstream root')
        apply(Path(sys.argv[1]))
        print('CMS exact detail guard and no-store applied')
    except (ValueError, OSError) as exc:
        print('ERROR:', exc, file=sys.stderr)
        raise SystemExit(1)
