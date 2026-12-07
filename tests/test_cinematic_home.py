#!/usr/bin/env python3
import importlib.util
import pathlib
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / 'scripts' / 'apply-cinematic-home.py'
spec = importlib.util.spec_from_file_location('cinema_home', SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class CinematicHomeTest(unittest.TestCase):
    SAMPLE = """      <FireworksCanvas />
<div className='hero-wrap w-full mb-4'>
<div className='home-content px-2 sm:px-10 pb-4 sm:pb-8 overflow-visible'>
            {/* 继续观看 */}
            {/* 根据配置动态渲染首页模块 */}"""

    def test_one_search_and_one_source_entry_without_duplicate_navigation(self):
        result = module.apply(self.SAMPLE)
        self.assertIn("data-cinema-version='v2.5-editorial-home'", result)
        self.assertEqual(result.count("action='/search'"), 1)
        self.assertIn("method='get'", result)
        self.assertIn("name='q'", result)
        self.assertIn("type='search'", result)
        self.assertIn("type='submit'", result)
        self.assertIn("required", result)
        self.assertNotIn("href='/search'", result)
        self.assertEqual(result.count("href='/source-search'"), 1)
        self.assertNotIn("cinema-topbar-wordmark", result)
        self.assertNotIn("cinema-topbar-links", result)
        self.assertNotIn("cinema-channel-nav", result)
        self.assertNotIn("cinema-discovery-bar", result)
        self.assertNotIn("cinema-catalog-anchor", result)
        self.assertNotIn("href='/favorites'", result)
        self.assertIn("{/* 继续观看 */}", result)
        self.assertIn("{/* 根据配置动态渲染首页模块 */}", result)
        self.assertEqual(result, module.apply(result))

    def test_existing_shelves_are_preserved(self):
        sample = self.SAMPLE + """
<section key='hotMovies' className='home-section home-section-movie mb-8'>
<section key='hotAnime' className='home-section home-section-anime mb-8'>
<section key='hotTvShows' className='home-section home-section-tv mb-8'>
<section key='hotVarietyShows' className='home-section home-section-variety mb-8'>"""
        output = module.apply(sample)
        for item in ["hotMovies", "hotAnime", "hotTvShows", "hotVarietyShows"]:
            self.assertIn("key='" + item + "'", output)
        for lane in ("cinema-lane-feature", "cinema-lane-anime", "cinema-lane-series", "cinema-lane-variety"):
            self.assertEqual(output.count(lane), 1)
        self.assertEqual(output, module.apply(output))

    def test_rated_discovery_uses_real_scores_and_excludes_duplicate_posters(self):
        mock = self.SAMPLE + """
  const renderModule = (moduleId: string) => {
    switch (moduleId) {
      case 'hotMovies':
        return (
          <section key='hotMovies' className='home-section home-section-movie mb-8'>
            <ScrollableRow>
              {loading ? [] : hotMovies.map((movie) => (
                <div key={movie.id}><VideoCard title={movie.title} /></div>
              ))}
            </ScrollableRow>
          </section>
        );
      case 'hotAnime':
        return (
          <section key='hotAnime' className='home-section home-section-anime mb-8'>
          </section>
        );
    }
  };
"""
        output = module.apply(mock)
        self.assertIn('cinemaHighlyRated.length >= 7', output)
        self.assertIn('score >= 8.5 && score <= 10', output)
        self.assertIn('cinemaHighRatedIds.has(movie.id)', output)
        self.assertIn('.slice(0, 8)', output)
        self.assertIn('cinemaHighlyRated.length < 7 || !cinemaHighRatedIds.has(movie.id)', output)
        self.assertIn("<div key='hotMovies' className='cinema-movie-collection'>", output)
        self.assertIn('评分不代表播放资源画质', output)
        self.assertEqual(output.count("cinema-lane-rated mb-8"), 1)
        self.assertEqual(output, module.apply(output))

    def test_desktop_layout_and_mobile_original_header(self):
        css = (SCRIPT.parents[1] / 'custom' / 'cinematic-home-v2.5.css').read_text(encoding='utf-8')
        self.assertIn('.cinema-topbar-main', css)
        self.assertIn('.cinema-source-link', css)
        self.assertIn('@media (max-width: 767px)', css)
        self.assertIn('.cinema-topbar { display: none;', css)
        self.assertIn('.cinema-home-content .media-row', css)
        self.assertIn('max-width: none !important', css)
        self.assertIn('padding-left: 0 !important', css)
        self.assertIn('.cinema-lane-rated', css)
        self.assertNotIn('max-width: 1680px !important', css)
        self.assertNotIn('.cinema-lane-feature .media-row > div:first-child', css)
        self.assertNotIn('margin-inline: -22px !important', css)
        self.assertNotIn('width: calc(100% + 44px) !important', css)
        self.assertIn('height: clamp(305px, 27vw, 385px)', css)
        self.assertIn('margin: 0 0 29px !important', css)
        self.assertIn('.cinema-lane-anime', css)
        self.assertIn('.cinema-lane-series', css)
        self.assertNotIn('V2.1.1: screenshot-driven layout correction', css)

    def test_unknown_structure_fails_closed(self):
        with self.assertRaises(ValueError):
            module.apply('arbitrary upstream markup')

if __name__ == '__main__':
    unittest.main()
