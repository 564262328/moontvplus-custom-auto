import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

script = Path(__file__).resolve().parents[1] / "scripts/apply-preview-sources.py"
spec = importlib.util.spec_from_file_location("apply_preview_sources", script)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def source(key):
    return {"key": key, "name": key, "api": "https://example.org/" + key,
            "disabled": False, "from": "custom"}

def config(items):
    return {"Role": "owner", "Config": {"SourceConfig": items, "SpecialSourceApis": []}}

class Fake:
    def __init__(self, fail=None, refuse_delete=False):
        self.data = config([source("existing")])
        self.calls = []
        self.fail = fail
        self.refuse_delete = refuse_delete
    def config(self):
        return copy.deepcopy(self.data)
    def change(self, body):
        self.calls.append(body.copy())
        items = self.data["Config"]["SourceConfig"]
        if body["action"] == "add":
            item = {k:v for k,v in body.items() if k != "action"}
            item.update({"from":"custom", "disabled":False})
            items.append(item)
            if body["key"] == self.fail:
                raise RuntimeError("response lost after write")
        elif body["action"] == "delete":
            if self.refuse_delete:
                raise RuntimeError("delete failed")
            items[:] = [s for s in items if s["key"] != body["key"]]

class ApplyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.backup = Path(self.tmp.name) / "backup.json"
        self.src = config([source("a"), source("b")])
    def test_real_upstream_response_contract(self):
        client = object.__new__(mod.Preview)
        client.request = Mock(return_value={"ok": True})
        client.change({"action": "add", "key": "a"})
        client.request.assert_called_once_with("/api/admin/source", {"action": "add", "key": "a"})
        client.request.return_value = {"success": True}
        with self.assertRaises(mod.Rejected):
            client.change({"action": "add", "key": "a"})

    def test_optional_detail_null(self):
        op = {"key": "a", "name": "a", "api": "https://example.org/a"}
        self.assertTrue(mod.matches(dict(source("a"), detail=None), op))

    def test_dry_run(self):
        client = Fake()
        self.assertEqual(mod.apply(client, self.src, ["a"], self.backup), 1)
        self.assertFalse(self.backup.exists())
        self.assertEqual(client.calls, [])
    def test_success_preserves_existing_and_backup(self):
        client = Fake()
        original = client.config()
        self.assertEqual(mod.apply(client, self.src, ["a","b"], self.backup, True), 2)
        self.assertEqual(json.loads(self.backup.read_text()), original)
        self.assertEqual(self.backup.stat().st_mode & 0o777, 0o600)
        self.assertEqual(set(mod.entries(client.config())), {"existing","a","b"})
    def test_lost_response_after_write_rolls_back(self):
        client = Fake(fail="b")
        original = client.config()
        with self.assertRaisesRegex(mod.Rejected, "IMPORT_FAILED"):
            mod.apply(client, self.src, ["a","b"], self.backup, True)
        self.assertEqual(client.config(), original)
        self.assertEqual([x["key"] for x in client.calls if x["action"]=="delete"], ["b","a"])
    def test_unverified_rollback(self):
        client = Fake(fail="b", refuse_delete=True)
        with self.assertRaisesRegex(mod.Rejected, "ROLLBACK_UNVERIFIED"):
            mod.apply(client, self.src, ["a","b"], self.backup, True)
        self.assertTrue(self.backup.exists())
    def test_existing_backup_prevents_write(self):
        self.backup.write_text("keep")
        client = Fake()
        with self.assertRaises(FileExistsError):
            mod.apply(client, self.src, ["a"], self.backup, True)
        self.assertEqual(client.calls, [])
        self.assertEqual(self.backup.read_text(), "keep")

if __name__ == "__main__":
    unittest.main()
