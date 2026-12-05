#!/usr/bin/env python3
"""Enable direct MP4 alongside HLS for ordinary CMS result/detail playback.

Apply after apply-search-coverage.py. Fail closed if upstream parsing changes.
"""
from pathlib import Path
import sys

OLD = r"/\.m3u8(?:[?#].*)?$/i.test("
NEW = r"/\.(?:m3u8|mp4)(?:[?#].*)?$/i.test("

def apply(source: str) -> str:
    if OLD not in source:
        if source.count(NEW) == 3:
            return source
        raise ValueError("missing expected HLS parsing predicates")
    if source.count(OLD) != 3:
        raise ValueError(f"expected three HLS parsing predicates, found {source.count(OLD)}")
    return source.replace(OLD, NEW)

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: apply-cms-mp4-support.py src/lib/downstream.ts")
    path = Path(sys.argv[1])
    source = path.read_text(encoding="utf-8")
    changed = apply(source)
    if changed != source:
        path.write_text(changed, encoding="utf-8")
    print("CMS MP4/HLS parsing verified")

if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
