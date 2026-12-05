import copy
import importlib.util
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/prepare-preview-sources.py"
spec = importlib.util.spec_from_file_location("prepare_preview_sources", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def config(items=(), special=()):
    return {"Config": {"SourceConfig": list(items), "SpecialSourceApis": list(special),
                       "UserConfig": {"secret": "not transferred"}}}

def source(key="ordinary", **kw):
    return dict({"key": key, "name": "Authorized sample", "api": "https://example.org/cms",
                 "disabled": False, "from": "custom"}, **kw)

class PrepareTests(unittest.TestCase):
    def test_allowlisted_fields_and_no_mutation(self):
        src = config([source(detail="https://example.org/detail", secret="private")])
        dst = config()
        original = copy.deepcopy((src, dst))
        self.assertEqual(mod.prepare(src, dst, ["ordinary", "ordinary"]), [
            {"action": "add", "key": "ordinary", "name": "Authorized sample",
             "api": "https://example.org/cms", "detail": "https://example.org/detail"}])
        self.assertEqual((src, dst), original)

    def test_reject_classification_missing(self):
        for src, dst in [( {"SourceConfig": []}, config()), (config(), {"SourceConfig": []})]:
            with self.assertRaises(ValueError):
                mod.prepare(src, dst, ["ordinary"])

    def test_exclusions(self):
        for key in ("openlist", "xiaoya", "emby1", "tvbox:test"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                mod.prepare(config([source(key)]), config(), [key])
        for src, dst in [(config([source()], ["ordinary"]), config()),
                         (config([source()]), config(special=["ordinary"]))]:
            with self.assertRaises(ValueError):
                mod.prepare(src, dst, ["ordinary"])

    def test_disabled_missing_proxy(self):
        for items in ([], [source(disabled=True)], [source(proxyMode=True)]):
            with self.assertRaises(ValueError):
                mod.prepare(config(items), config(), ["ordinary"])

    def test_no_overwrites_or_duplicates(self):
        for src, dst in [(config([source()]), config([source()])),
                         (config([source(), source()]), config()),
                         (config([source()]), config([source("other")]))]:
            with self.assertRaises(ValueError):
                mod.prepare(src, dst, ["ordinary"])

    def test_invalid_api_and_credentials(self):
        for url in ("", "file:///etc/passwd", "https://u:p@example.org/cms",
                    "https://example.org/cms?token=private", "https://example.org/cms#fragment"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                mod.prepare(config([source(api=url)]), config(), ["ordinary"])

    def test_cli_output_is_private_and_never_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, dst, out = (root / name for name in ("src.json", "dst.json", "out.json"))
            src.write_text(json.dumps(config([source()])))
            dst.write_text(json.dumps(config()))
            cmd = [sys.executable, str(SCRIPT), "--source", str(src), "--target", str(dst),
                   "--approve-key", "ordinary", "--output", str(out)]
            first = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o600)
            original = out.read_bytes()
            self.assertEqual(len(json.loads(original)), 1)
            second = subprocess.run(cmd, capture_output=True, text=True)
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual(out.read_bytes(), original)
            self.assertNotIn("example.org", first.stdout + first.stderr + second.stdout + second.stderr)

if __name__ == "__main__":
    unittest.main()
