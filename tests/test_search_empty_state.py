#!/usr/bin/env python3
"""Search landing is informative, guarded and does not alter special sources."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('search_landing', ROOT / 'scripts' / 'apply-search-empty-state.py')
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)

class SearchEmptyStateTest(unittest.TestCase):
    SAMPLE = """return (
  <PageLayout activePath={searchBase}>
    {/* /under 入口下展示特殊源的继续观看（播放记录按入口隔离） */}
              {searchBase === SPECIAL_SOURCE_PATH && activeTab === 'video' && (
                <ContinueWatching />
              )}
              {searchHistory.length > 0 && (
      <section>search history</section>
    )}
  </PageLayout>
);"""

    def test_ordinary_search_only_and_actual_navigation(self):
        output = mod.apply(self.SAMPLE)
        self.assertEqual(output.count("className='moontv-search-welcome'"), 1)
        self.assertIn("searchBase !== SPECIAL_SOURCE_PATH", output)
        self.assertIn("!submittedSearchQuery", output)
        self.assertIn("!showResults", output)
        self.assertIn("searchHistory.length === 0", output)
        self.assertIn("href='/douban?type=movie'", output)
        self.assertIn("href='/source-search'", output)
        self.assertIn("{sourceSearchEnabled &&", output)
        self.assertIn('ContinueWatching', output)
        self.assertEqual(output, mod.apply(output))

    def test_unknown_markup_fails(self):
        with self.assertRaisesRegex(ValueError, "expected one special-source context anchor"):
            mod.apply("<main>changed</main>")

    def test_css_scoped_and_responsive(self):
        css = (ROOT / 'custom' / 'search-empty-state.css').read_text()
        self.assertIn('.moontv-search-page .moontv-search-welcome', css)
        self.assertIn('@media (max-width: 767px)', css)
        self.assertNotIn('body {', css)
if __name__ == '__main__':
    unittest.main()
