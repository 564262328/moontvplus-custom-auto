#!/usr/bin/env python3
"""Insert a grounded, route-aware empty-search guide without altering search state."""
from pathlib import Path
import sys

def apply(source: str) -> str:
    marker = "className='moontv-search-welcome'"
    if marker in source:
        if source.count(marker) != 1:
            raise ValueError("duplicate empty-search welcome panel")
        return source
    anchor = """              {searchHistory.length > 0 && ("""
    # The search page has more than one history conditional. Insert only into
    # the no-query branch after the special-source ContinueWatching block.
    context = """              {searchBase === SPECIAL_SOURCE_PATH && activeTab === 'video' && (
                <ContinueWatching />
              )}
"""
    if source.count(context) != 1:
        raise ValueError(f"expected one special-source context anchor, got {source.count(context)}")
    context_pos = source.index(context) + len(context)
    if not source.startswith(anchor, context_pos):
        raise ValueError("search landing history anchor moved; refusing to guess")
    guide = """              {/* Ordinary search landing only; never show in special-source context. */}
              {searchBase !== SPECIAL_SOURCE_PATH &&
                !submittedSearchQuery &&
                !showResults &&
                searchHistory.length === 0 && (
                  <section className='moontv-search-welcome' aria-labelledby='search-welcome-heading'>
                    <div className='moontv-search-welcome-kicker'>MOONTVPLUS / DISCOVER</div>
                    <h2 id='search-welcome-heading'>从一部想看的电影开始</h2>
                    <p>
                      输入电影、剧集或演员关键词，按回车即可查找已配置的视频源。
                      结果是否可播放取决于实际片源。
                    </p>
                    <div className='moontv-search-welcome-links'>
                      <Link href='/douban?type=movie'>浏览电影分类</Link>
                      {sourceSearchEnabled && (
                        <Link href='/source-search'>按片源浏览</Link>
                      )}
                    </div>
                    <div className='moontv-search-welcome-footnote'>
                      搜索结果与媒体清晰度由实际视频源决定，海报评分不代表资源画质。
                    </div>
                  </section>
                )}
"""
    return source[:context_pos] + guide + source[context_pos:]

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: apply-search-empty-state.py SearchPageClient.tsx")
    path = Path(sys.argv[1])
    before = path.read_text(encoding="utf-8")
    after = apply(before)
    if before != after:
        path.write_text(after, encoding="utf-8")
    print("Search landing guidance applied safely")

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
