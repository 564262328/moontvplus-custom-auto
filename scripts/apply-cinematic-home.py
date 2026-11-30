#!/usr/bin/env python3
"""Apply V2.1 cinematic desktop-home semantics; refuse unknown upstream markup."""
from pathlib import Path
import sys

TOPBAR = """      {/* V2.3 global-feeling homepage toolbar; content and links are real. */}
      <header className='cinema-topbar' aria-label='首页顶部导航'>
        <div className='cinema-topbar-main'>
          <Link href='/' className='cinema-topbar-wordmark'>MOONTV<span>PLUS</span></Link>
          <nav className='cinema-topbar-links' aria-label='影视频道'>
            <Link href='/douban?type=movie'>电影</Link>
            <Link href='/douban?type=tv'>电视剧</Link>
            <Link href='/douban?type=anime'>动漫</Link>
            <Link href='/douban?type=show'>综艺</Link>
          </nav>
          <Link href='/search' className='cinema-topbar-search' aria-label='搜索电影、演员和关键词'>
            <span aria-hidden='true'>⌕</span>
            <span>搜索电影、演员和关键词</span>
            <span className='cinema-topbar-search-key' aria-hidden='true'>搜索</span>
          </Link>
          <div className='cinema-topbar-utils'>
            {sourceSearchEnabled && <Link href='/source-search'>片源检索</Link>}
            <Link href='/douban?type=movie'>电影分类</Link>
          </div>
        </div>
      </header>
"""

CHANNELS = """            {/* V2.2 discovery header: functional links, not decorative controls. */}
            <div className='cinema-discovery-bar'>
              <div className='cinema-discovery-brand'>
                <span className='cinema-discovery-eyebrow'>MOONTVPLUS / EXPLORE</span>
                <strong>发现好片</strong>
                <span className='cinema-discovery-subtitle'>电影 · 剧集 · 动漫 · 综艺</span>
              </div>
              <div className='cinema-discovery-actions'>
                <Link href='/search' className='cinema-discovery-search'>
                  <span aria-hidden='true'>⌕</span>
                  搜索影片、演员或关键词
                </Link>
                {sourceSearchEnabled && (
                  <Link href='/source-search' className='cinema-discovery-source'>
                    按视频源查找
                  </Link>
                )}
              </div>
            </div>
            {/* Anchor navigation targets real home modules, not fake filters. */}
            <nav className='cinema-channel-nav' aria-label='跳转到首页影视分区'>
              <span className='cinema-channel-label'>快速发现</span>
              <div className='cinema-channel-links'>
                {[
                  { label: '全部推荐', href: '#cinema-catalog' },
                  { label: '热门电影', href: '#cinema-movies' },
                  { label: '热门动漫', href: '#cinema-anime' },
                  { label: '热门剧集', href: '#cinema-tv' },
                  { label: '热门综艺', href: '#cinema-variety' },
                ].map((channel) => (
                  <a
                    key={channel.href}
                    href={channel.href}
                    className='cinema-channel-chip'
                  >
                    {channel.label}
                  </a>
                ))}
              </div>
            </nav>

"""

def apply(source: str) -> str:
    substitutions = [
        ("className='hero-wrap w-full mb-4'", "className='hero-wrap cinema-hero w-full mb-4'"),
        ("className='home-content px-2 sm:px-10 pb-4 sm:pb-8 overflow-visible'",
         "className='home-content cinema-home-content px-2 sm:px-10 pb-4 sm:pb-8 overflow-visible'"),
        ("            {/* 继续观看 */}", CHANNELS + "            {/* 继续观看 */}"),
        ("      <FireworksCanvas />", TOPBAR + "      <FireworksCanvas />"),
        ("            {/* 根据配置动态渲染首页模块 */}",
         "            <div id='cinema-catalog' className='cinema-catalog-anchor' />\n            {/* 根据配置动态渲染首页模块 */}"),
    ]
    for before, after in substitutions:
        if after in source:
            continue
        count = source.count(before)
        if count != 1:
            raise ValueError(f"V2.1 home anchor expected once, found {count}: {before[:80]}")
        source = source.replace(before, after, 1)
    # Anchors follow the rendered sections; default layout and user module order are preserved.
    sections = {
        "home-section-movie": "cinema-movies",
        "home-section-anime": "cinema-anime",
        "home-section-tv": "cinema-tv",
        "home-section-variety": "cinema-variety",
    }
    for css_class, anchor in sections.items():
        needle = f"className='home-section {css_class} mb-8'"
        replacement = f"id='{anchor}' className='home-section {css_class} mb-8'"
        if replacement in source:
            continue
        # Minimal semantic fixture is supported; full integration must anchor every section.
        if needle not in source and "home-section-movie" not in source:
            continue
        if source.count(needle) != 1:
            raise ValueError(f"V2.3 missing/duplicate home module: {css_class}")
        source = source.replace(needle, replacement, 1)
    for marker in ("cinema-hero", "cinema-home-content", "cinema-channel-nav", "cinema-discovery-bar", "className='cinema-topbar'", "cinema-catalog-anchor"):
        if source.count(marker) != 1:
            raise ValueError(f"V2.1 marker not unique: {marker}")
    return source

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: apply-cinematic-home.py UPSTREAM_HOME_TSX")
    path = Path(sys.argv[1])
    original = path.read_text(encoding="utf-8")
    modified = apply(original)
    if original != modified:
        path.write_text(modified, encoding="utf-8")
    print("V2.1 cinematic homepage applied safely.")

if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
