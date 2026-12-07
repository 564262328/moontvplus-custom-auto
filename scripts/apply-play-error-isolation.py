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

MATCH_REPLACEMENTS = [
  [
    "return title\n        .replace(/[\\s\\u3000]/g, '')",
    "return title\n        .replace(/[\\uff01-\\uff5e]/g, (ch) => String.fromCharCode(ch.charCodeAt(0) - 0xfee0))\n        .replace(/[\\s\\u3000]/g, '')"
  ],
  [
    "? result.year.toLowerCase() === videoYearRef.current.toLowerCase() ||\n              !result.year ||",
    "? !result.year ||\n              result.year.toLowerCase() === videoYearRef.current.toLowerCase() ||"
  ],
  [
    "if (cachedPayload.status === 'complete') {",
    "if (cachedPayload.status === 'complete' && cachedResults.length > 0) {"
  ]
]
def improve_matching(text):
    for before, after in MATCH_REPLACEMENTS:
        if text.count(after) == 1 and text.count(before) == 0:
            continue
        if text.count(before) != 1 or after in text:
            raise ValueError("playback matching anchor changed")
        text = text.replace(before, after, 1)
    return text

if __name__ == "__main__":
    path = Path(sys.argv[1])
    path.write_text(improve_matching(transform(path.read_text(encoding="utf-8"))), encoding="utf-8")
