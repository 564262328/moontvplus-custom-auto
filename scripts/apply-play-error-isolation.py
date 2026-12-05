#!/usr/bin/env python3
"""Suppress unclassified playback-error recommendations, fail closed."""
from pathlib import Path
import sys
ANCHOR = "{hasCompletedSearchRequest && fallbackRecommendations.length > 0 && ("
GUARD = "{/* Unclassified CMS results must not become error-page recommendations. */}\n            {false && hasCompletedSearchRequest && fallbackRecommendations.length > 0 && ("
def transform(text):
    if text.count(GUARD) == 1 and text.count(ANCHOR) == 0:
        return text
    if text.count(ANCHOR) != 1 or GUARD in text:
        raise ValueError("playback error recommendation anchor changed")
    return text.replace(ANCHOR, GUARD, 1)
if __name__ == "__main__":
    path = Path(sys.argv[1])
    path.write_text(transform(path.read_text(encoding="utf-8")), encoding="utf-8")
