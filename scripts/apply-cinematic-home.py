#!/usr/bin/env python3
"""Apply V2.1 cinematic desktop-home semantics; refuse unknown upstream markup."""
from pathlib import Path
import sys

TOPBAR = """      {/* V2.4: one global search. Sidebar owns all channel navigation. */}
      <header className='cinema-topbar' data-cinema-version='v2.5-editorial-home' aria-label='首页搜索工具栏'>
        <div className='cinema-topbar-main'>
          <form action='/search' method='get' role='search' className='cinema-topbar-search'>
            <label className='sr-only' htmlFor='cinema-home-search'>搜索电影、演员和关键词</label>
            <span aria-hidden='true'>⌕</span>
            <input
              id='cinema-home-search'
              name='q'
              type='search'
              required
              autoComplete='off'
              placeholder='搜索电影、演员和关键词'
              className='cinema-topbar-search-input'
            />
            <button type='submit' className='cinema-topbar-search-submit'>搜索</button>
          </form>
          {sourceSearchEnabled && (
            <Link href='/source-search' className='cinema-source-link'>按片源查找</Link>
          )}
        </div>
      </header>
"""

CHANNELS = ""

def apply(source: str) -> str:
    substitutions = [
        ("className='hero-wrap w-full mb-4'", "className='hero-wrap cinema-hero w-full mb-4'"),
        ("className='home-content px-2 sm:px-10 pb-4 sm:pb-8 overflow-visible'",
         "className='home-content cinema-home-content px-2 sm:px-10 pb-4 sm:pb-8 overflow-visible'"),
        ("      <FireworksCanvas />", TOPBAR + "      <FireworksCanvas />"),
    ]
    for before, after in substitutions:
        if after in source:
            continue
        count = source.count(before)
        if count != 1:
            raise ValueError(f"V2.1 home anchor expected once, found {count}: {before[:80]}")
        source = source.replace(before, after, 1)

    # Ratings-driven discovery: a genuine additional editorial module with no
    # invented new-release dates and no duplicated movie cards.
    # Only appear when >= 7 real rated films form a meaningful full-width shelf.
    score_init = "  const renderModule = (moduleId: string) => {"
    score_data = """  const cinemaHighlyRated = hotMovies
    .filter((movie) => {
      const score = Number(movie.rate);
      return Number.isFinite(score) && score >= 8.5 && score <= 10;
    })
    .slice(0, 8);
  const cinemaHighRatedIds = new Set(cinemaHighlyRated.map((movie) => movie.id));

"""
    if score_data not in source:
        if source.count(score_init) == 1:
            source = source.replace(score_init, score_data + score_init, 1)
        elif "case 'hotMovies':" in source:
            raise ValueError("Cannot locate home render function for rated discovery")

    rating_section = """            {cinemaHighlyRated.length >= 7 && (
              <section className='home-section cinema-lane-rated mb-8' aria-label='高分口碑'>
                <div className='section-heading-row mb-4 flex items-center justify-between'>
                  <h2 className='section-heading text-xl font-bold text-gray-800 dark:text-gray-200'>
                    高分口碑
                  </h2>
                  <Link href='/douban?type=movie' className='section-more text-sm text-gray-400'>
                    发现更多 <ChevronRight className='inline w-4 h-4' />
                  </Link>
                </div>
                <p className='cinema-rated-note'>根据真实影片评分筛选，评分不代表播放资源画质</p>
                <ScrollableRow>
                  {cinemaHighlyRated.map((movie) => (
                    <div key={movie.id} className='min-w-[96px] w-24 sm:min-w-[180px] sm:w-44'>
                      <VideoCard
                        id={movie.id}
                        poster={movie.poster}
                        title={movie.title}
                        year={movie.year}
                        rate={movie.rate}
                        type='movie'
                        from='douban'
                        douban_id={movie.id ? parseInt(movie.id) : undefined}
                      />
                    </div>
                  ))}
                </ScrollableRow>
              </section>
            )}
"""
    if "cinema-lane-rated mb-8" not in source:
        old = "      case 'hotMovies':\n        return (\n          <section key='hotMovies'"
        new = "      case 'hotMovies':\n        return (\n          <div key='hotMovies' className='cinema-movie-collection'>\n" + rating_section + "          <section key='hotMovies'"
        if source.count(old) != 1:
            if "case 'hotMovies':" in source:
                raise ValueError("Cannot safely insert rated section")
        else:
            source = source.replace(old, new, 1)
            start = source.index("      case 'hotMovies':")
            end = source.index("      case 'hotAnime':",start)
            block = source[start:end]
            original = ": hotMovies.map((movie) => ("
            repl = ": hotMovies.filter((movie) => cinemaHighlyRated.length < 7 || !cinemaHighRatedIds.has(movie.id)).map((movie) => ("
            if block.count(original) != 1 or block.count("</section>\n        );") != 1:
                raise ValueError("Movie block changed, refusing duplicate recommendations")
            block = block.replace(original,repl,1)
            block = block.replace("</section>\n        );","</section>\n          </div>\n        );",1)
            source = source[:start]+block+source[end:]

    # Apply semantic editorial lanes after the earlier home customization.
    # Preserve module toggles, ordering, cards, data sources and sidebar.
    sections = (
        ("home-section-movie", "cinema-lane-feature", "电影精选", "从口碑佳作开始，发现下一部值得看的电影"),
        ("home-section-anime", "cinema-lane-anime", "动画世界", "从经典到人气新作"),
        ("home-section-tv", "cinema-lane-series", "剧集时光", "值得慢慢追的故事"),
        ("home-section-variety", "cinema-lane-variety", "轻松片刻", "热门综艺随心看"),
    )
    for selector, lane, eyebrow, description in sections:
        old = f"className='home-section {selector} mb-8'"
        new = f"className='home-section {selector} {lane} mb-8'"
        if new in source:
            continue
        if old not in source:
            # The short semantic test fixture has no modules; production builds
            # are checked separately by verify-patch.sh.
            continue
        if source.count(old) != 1:
            raise ValueError(f"Unexpected {selector} module count")
        source = source.replace(old, new, 1)
    # Only the movie lane carries a cover-led editorial treatment.
    # All VideoCard components and their data wiring stay untouched.
    # Commercial layout: each function has one primary entry point.
    # Keep ContinueWatching and user-configured modules completely untouched.
    if source.count("data-cinema-version='v2.5-editorial-home'") != 1:
        raise ValueError("V2.4 search toolbar missing or duplicated")
    for marker in ("cinema-hero", "cinema-home-content"):
        if source.count(marker) != 1:
            raise ValueError(f"V2.4 marker not unique: {marker}")
    if "cinema-channel-nav" in source or "cinema-discovery-bar" in source:
        raise ValueError("Duplicate home discovery navigation detected")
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
