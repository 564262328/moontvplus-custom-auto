#!/usr/bin/env python3
"""Keep authenticated search responses private and preserve ordinary filtering."""
from pathlib import Path
import sys

OLD = "if (!config.SiteConfig.DisableYellowFilter) {"
GUARD = "if (!specialOnly && !config.SiteConfig.DisableYellowFilter) {"
CATEGORY = "const typeName = result.type_name || '';"
CATEGORY_NEW = "const typeName = String(result.type_name || '').normalize('NFKC').toLowerCase();"
WORD = "typeName.includes(word)"
WORD_NEW = "typeName.includes(word.normalize('NFKC').toLowerCase())"
CACHE = """'Cache-Control': `public, max-age=${cacheTime}, s-maxage=${cacheTime}`,
          'CDN-Cache-Control': `public, s-maxage=${cacheTime}`,
          'Vercel-CDN-Cache-Control': `public, s-maxage=${cacheTime}`,
          'Netlify-Vary': 'query',"""
PRIVATE = """'Cache-Control': 'private, no-store, max-age=0',
          'CDN-Cache-Control': 'no-store',
          'Vercel-CDN-Cache-Control': 'no-store',
          'Vary': 'Cookie',"""

def replace_checked(text, old, new, count):
    if text.count(new) == count and text.count(old) == 0:
        return text
    if text.count(old) != count or new in text:
        raise ValueError("search isolation anchor missing or ambiguous")
    return text.replace(old, new)

def transform(text, expected, streaming=False):
    text = replace_checked(text, OLD, GUARD, expected)
    text = replace_checked(text, CATEGORY, CATEGORY_NEW, expected)
    text = replace_checked(text, WORD, WORD_NEW, expected)
    if streaming:
        text = replace_checked(text, "'Cache-Control': 'no-cache',", "'Cache-Control': 'private, no-store, max-age=0',", 1)
    else:
        text = replace_checked(text, CACHE, PRIVATE, 2)
        cache_line = "    const cacheTime = await getCacheTime();\n"
        if text.count(cache_line) not in (0, 2):
            raise ValueError("unexpected cache time declaration")
        text = text.replace(cache_line, "")
        text = text.replace("getAvailableApiSites, getCacheTime, getConfig", "getAvailableApiSites, getConfig")
    return text

def main(root):
    targets = [(root / "src/app/api/search/route.ts", 1, False),
               (root / "src/app/api/search/ws/route.ts", 3, True)]
    changes = [(p, transform(p.read_text(encoding="utf-8"), n, streaming)) for p, n, streaming in targets]
    for p, text in changes:
        p.write_text(text, encoding="utf-8")
    print("Search isolation and private response cache policy applied.")

if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("."))
