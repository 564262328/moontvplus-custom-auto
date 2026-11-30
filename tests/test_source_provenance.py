#!/usr/bin/env python3
"""Regression coverage for source-reported (unverified) dates."""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'apply-source-provenance.py'

ROUTE = """interface CmsVideoItem {
  vod_play_url?: string;
}
/**
 * 获取指定视频源的分类视频列表
 */
export async function GET(request: NextRequest) {
  const specialOnly = request.nextUrl.searchParams.get('special') === '1';
  const apiSites = await getAvailableApiSites(authInfo.username, specialOnly);
  return { source_name: targetSite.name,
        source_name: targetSite.name,
  };
}
"""
# Intentionally minimal. The insertion contract depends on exactly one source result.
ROUTE = ROUTE.replace("  return { source_name: targetSite.name,\n", "  return {\n")
TYPES = """interface Other {
  source_name: string;
}
export interface SearchResult {
  source_name: string;
  poster: string;
}
"""
PAGE = """<div className='videos'>
  <VideoCard
                          onBeforeNavigate={saveSnapshot}
                        />
                      </div>
</div>"""

class SourceProvenanceTest(unittest.TestCase):
    def build_fixture(self, root):
        route = root / 'src/app/api/source-search/videos/route.ts'
        types = root / 'src/lib/types.ts'
        page = root / 'src/app/source-search/page.tsx'
        for p, value in ((route,ROUTE),(types,TYPES),(page,PAGE)):
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(value,encoding='utf-8')
        return route,types,page

    def test_is_idempotent_and_respects_special_source_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            route,types,page = self.build_fixture(root)
            for _ in range(2):
                proc = subprocess.run([sys.executable,str(SCRIPT),str(root)],capture_output=True,text=True)
                self.assertEqual(proc.returncode,0,proc.stderr)
            routetext = route.read_text(encoding='utf-8')
            typetext = types.read_text(encoding='utf-8')
            pagetext = page.read_text(encoding='utf-8')
            self.assertIn("getAvailableApiSites(authInfo.username, specialOnly)",routetext)
            self.assertIn("sourceReportedDay: sourceReportedDay(item.vod_time)",routetext)
            self.assertIn("utc.getUTCDate() !== day",routetext)
            self.assertIn("Date.now()",routetext)
            self.assertEqual(typetext.count("sourceReportedDay?: string"),1)
            self.assertIn("源站标注：{item.sourceReportedDay}",pagetext)
            self.assertIn("未经验证",pagetext)
            self.assertNotIn("最新上新",pagetext)

    def test_unknown_upstream_markup_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self.build_fixture(root)
            (root / 'src/app/source-search/page.tsx').write_text('changed',encoding='utf-8')
            proc = subprocess.run([sys.executable,str(SCRIPT),str(root)],capture_output=True,text=True)
            self.assertNotEqual(proc.returncode,0)
            self.assertIn('expected one anchor',proc.stderr)
if __name__ == '__main__':
    unittest.main()
