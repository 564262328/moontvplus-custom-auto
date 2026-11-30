#!/usr/bin/env python3
"""Apply V2.1 cinematic desktop-home semantics; refuse unknown upstream markup."""
from pathlib import Path
import sys

TOPBAR = """      {/* V2.4: one global search. Sidebar owns all channel navigation. */}
      <header className='cinema-topbar' data-cinema-version='v2.4-reduced-navigation' aria-label='首页搜索工具栏'>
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
    # Commercial layout: each function has one primary entry point.
    # Keep ContinueWatching and user-configured modules completely untouched.
    if source.count("data-cinema-version='v2.4-reduced-navigation'") != 1:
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
