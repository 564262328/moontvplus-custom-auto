#!/usr/bin/env python3
"""Add non-authoritative CMS source-reported dates to source-search safely."""
from pathlib import Path
import sys

ROOT = Path(sys.argv[1]) if len(sys.argv) == 2 else Path(".")
route = ROOT / "src/app/api/source-search/videos/route.ts"
types = ROOT / "src/lib/types.ts"
page = ROOT / "src/app/source-search/page.tsx"

def replace_once(source: str, before: str, after: str, label: str) -> str:
    if after in source:
        return source
    count = source.count(before)
    if count != 1:
        raise ValueError(f"{label}: expected one anchor, got {count}")
    return source.replace(before, after, 1)

def transform_route(s: str) -> str:
    s = replace_once(s, "  vod_play_url?: string;\n", "  vod_play_url?: string;\n  vod_time?: string; // CMS-reported; not an ingest or release timestamp\n", "route time field")
    anchor = "/**\n * 获取指定视频源的分类视频列表\n */"
    parse = """/**
 * Show only a calendar-valid, non-future source-reported DATE.
 * Do not infer a trusted publishing, indexing or first-availability time.
 * CMS timestamps are commonly timezone-naive, so the clock is discarded.
 */
function sourceReportedDay(value: unknown): string | undefined {
  if (typeof value !== 'string') return undefined;
  const match = /^(\\d{4})-(\\d{2})-(\\d{2})(?:[ T]\\d{2}:\\d{2}(?::\\d{2})?)?$/.exec(value.trim());
  if (!match) return undefined;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const utc = new Date(Date.UTC(year, month - 1, day));
  if (utc.getUTCFullYear() !== year || utc.getUTCMonth() !== month - 1 || utc.getUTCDate() !== day) return undefined;
  if (utc.getTime() > Date.now() + 86400000) return undefined;
  return match[1] + '-' + match[2] + '-' + match[3];
}

"""
    s = replace_once(s, anchor, parse + anchor, "date validator")
    s = replace_once(s,"        source_name: targetSite.name,\n","        source_name: targetSite.name,\n        sourceReportedDay: sourceReportedDay(item.vod_time),\n","route result metadata")
    return s

def transform_types(s: str) -> str:
    start = s.index("export interface SearchResult {")
    end = s.index("\n}", start)
    segment = s[start:end]
    anchor = "  source_name: string;\n"
    segment = replace_once(segment, anchor, anchor+"  sourceReportedDay?: string; // Unverified CMS date, not ingest time\n", "types")
    return s[:start] + segment + s[end:]

def transform_page(s: str) -> str:
    anchor = """                          onBeforeNavigate={saveSnapshot}
                        />
                      </div>"""
    new = """                          onBeforeNavigate={saveSnapshot}
                        />
                        {item.sourceReportedDay && (
                          <p className='source-report-day' title='源站自行标注的日期，未经验证，不代表平台入库或资源首次可播放时间'>
                            源站标注：{item.sourceReportedDay}
                          </p>
                        )}
                      </div>"""
    return replace_once(s,anchor,new,"browse card source date")

paths = ((route, transform_route), (types, transform_types), (page, transform_page))
transforms = [(p, fn(p.read_text(encoding="utf-8"))) for p,fn in paths]
for p,s in transforms:
    p.write_text(s,encoding="utf-8")
print("Source-reported date provenance applied to CMS listings (special-source isolation unchanged).")
