#!/usr/bin/env python3
"""Apply explicitly approved ordinary sources to the isolated local preview only.
Run on King, with exclusive preview admin access; never run in production.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:18081"
CONTAINER = "moontv-v21-preview"
ROOT = "/vol2/1000/Docker/moontvplus-v21-preview"
spec = importlib.util.spec_from_file_location("prepare", Path(__file__).with_name("prepare-preview-sources.py"))
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)

class Rejected(Exception):
    pass

def inspect_preview():
    result = subprocess.run(["docker", "inspect", CONTAINER], capture_output=True, text=True, timeout=10, check=True)
    data = json.loads(result.stdout)
    if len(data) != 1:
        raise Rejected("ambiguous container")
    c = data[0]
    env = set(c["Config"]["Env"])
    ports = c["NetworkSettings"]["Ports"].get("3000/tcp") or []
    if (c["Name"] != "/" + CONTAINER or not c["State"]["Running"]
        or not c["Config"]["Image"].startswith("ghcr.io/564262328/moontvplus-custom:preview-v21-pr5-")
        or "USERNAME=preview" not in env or "NEXT_PUBLIC_STORAGE_TYPE=d1" not in env
        or "SQLITE_DB_PATH=/app/.data/moontv-v21.db" not in env
        or not ports or any(p["HostPort"] != "18081" for p in ports)
        or not any(m["Source"] == ROOT + "/data" and m["Destination"] == "/app/.data" for m in c["Mounts"])):
        raise Rejected("preview identity mismatch")
    return c["Id"]

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise Rejected("redirect refused")

class Preview:
    def __init__(self, cookie):
        self.identity = inspect_preview()
        self.cookie = cookie
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    def request(self, path, body=None):
        if inspect_preview() != self.identity:
            raise Rejected("preview container changed")
        req = urllib.request.Request(BASE + path,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Cookie": self.cookie, "Content-Type": "application/json"})
        with self.opener.open(req, timeout=15) as response:
            return json.loads(response.read(4 * 1024 * 1024 + 1))
    def config(self):
        result = self.request("/api/admin/config")
        if result.get("Role") != "owner":
            raise Rejected("preview owner required")
        return result
    def change(self, body):
        result = self.request("/api/admin/source", body)
        if result.get("ok") is not True:
            raise Rejected("source operation not confirmed")

def entries(config):
    return {s["key"]: s for s in config["Config"]["SourceConfig"]}

def matches(entry, op):
    return (entry is not None and entry.get("from") == "custom"
            and entry.get("disabled") is False and not entry.get("proxyMode")
            and all(entry.get(k) == op.get(k) for k in ("key", "name", "api"))
            and (entry.get("detail") or "") == (op.get("detail") or ""))

def private_backup(path, config):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(config, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())

def apply(client, source, approved, backup, execute=False):
    before = client.config()
    ops = prepare.prepare(source, before, approved)
    if not ops:
        raise Rejected("no approved imports")
    if not execute:
        return len(ops)
    private_backup(backup, before)
    attempted = []
    try:
        for op in ops:
            current = client.config()
            if op["key"] in entries(current):
                raise Rejected("target changed")
            if prepare.prepare(source, current, [op["key"]]) != [op]:
                raise Rejected("source plan changed")
            attempted.append(op)
            client.change(op)
            after = client.config()
            if not matches(entries(after).get(op["key"]), op) or op["key"] in after["Config"]["SpecialSourceApis"]:
                raise Rejected("verification failed")
    except Exception:
        try:
            for op in reversed(attempted):
                now = client.config()
                item = entries(now).get(op["key"])
                if item is None:
                    continue
                if not matches(item, op) or op["key"] in now["Config"]["SpecialSourceApis"]:
                    raise Rejected("rollback identity mismatch")
                client.change({"action": "delete", "key": op["key"]})
                if op["key"] in entries(client.config()):
                    raise Rejected("rollback not verified")
        except Exception:
            raise Rejected("ROLLBACK_UNVERIFIED: retain private backup; manual review required") from None
        raise Rejected("IMPORT_FAILED: attempted additions absent after rollback") from None
    return len(ops)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--approve-key", action="append", required=True)
    p.add_argument("--backup", type=Path, required=True)
    p.add_argument("--execute", action="store_true")
    args = p.parse_args()
    try:
        cookie = os.environ.get("MOONTV_PREVIEW_COOKIE", "")
        if not cookie or "\n" in cookie or "\r" in cookie:
            raise Rejected("preview session required")
        count = apply(Preview(cookie), json.loads(args.source.read_text()), args.approve_key,
                      args.backup, args.execute)
        print("IMPORT_PASS" if args.execute else "DRY_RUN_READY", count)
    except Rejected as exc:
        p.exit(1, str(exc) + "\n")
    except Exception:
        p.exit(1, "Import rejected; inspect local environment privately.\n")

if __name__ == "__main__":
    main()
