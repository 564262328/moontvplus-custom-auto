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

    def test_transforms_and_preserves_watch_history(self):
        result = module.apply(self.SAMPLE)
        self.assertIn('cinema-hero', result)
        self.assertIn('cinema-channel-nav', result)
        self.assertIn('cinema-discovery-bar', result)
        self.assertIn('cinema-topbar', result)
        self.assertIn("data-cinema-version='v2.3-navigation'", result)
        self.assertIn('cinema-discovery-note', result)
        self.assertEqual(result.count("href='/search'"), 1)
        self.assertEqual(result.count("href='/source-search'"), 1)
        self.assertIn('cinema-catalog-anchor', result)
        self.assertIn("href: '#cinema-movies'", result)
        self.assertIn("href='/douban?type=movie'", result)
        self.assertNotIn("href='/favorites'", result)
        self.assertIn("href='/search'", result)
        self.assertIn("href='/source-search'", result)
        self.assertIn('sourceSearchEnabled &&', result)
        self.assertIn('/douban?type=anime', result)
        self.assertIn('{/* 继续观看 */}', result)
        self.assertNotIn('/under', result)
        self.assertEqual(result, module.apply(result))

    def test_desktop_shelves_break_out_of_old_fixed_width(self):
        css = (SCRIPT.parents[1] / 'custom' / 'cinematic-home-v2.1.css').read_text(encoding='utf-8')
        self.assertIn('.cinema-home-content .home-section:not(.continue-watching) .media-row > div', css)
        self.assertIn('max-width: none !important', css)
        self.assertIn('.cinema-hero .hero-content', css)
        self.assertIn('.cinema-discovery-search:focus-visible', css)
        self.assertIn('height: clamp(340px, 32vw, 460px)', css)
        self.assertIn('width: clamp(142px,11.1vw,186px)', css)
        self.assertIn('@media (max-width: 767px)', css)
        self.assertIn('.cinema-topbar-main', css)
        self.assertIn('#cinema-movies', css)

    def test_actual_home_module_anchors(self):
        sample = self.SAMPLE + """
<section key='hotMovies' className='home-section home-section-movie mb-8'>
<section key='hotAnime' className='home-section home-section-anime mb-8'>
<section key='hotTvShows' className='home-section home-section-tv mb-8'>
<section key='hotVarietyShows' className='home-section home-section-variety mb-8'>"""
        result = module.apply(sample)
        for marker in ("cinema-movies", "cinema-anime", "cinema-tv", "cinema-variety"):
            self.assertIn("id='" + marker + "'", result)
        self.assertEqual(result, module.apply(result))

    def test_unknown_structure_fails_closed(self):
        with self.assertRaises(ValueError):
            module.apply('arbitrary upstream markup')

if __name__ == '__main__':
    unittest.main()
