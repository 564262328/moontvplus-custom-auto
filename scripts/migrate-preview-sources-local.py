#!/usr/bin/env python3
"""King-only interactive migration. No credentials or configuration leave localhost."""
import argparse
import fcntl
import getpass
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import urllib.request
import urllib.error

spec = importlib.util.spec_from_file_location("executor", Path(__file__).with_name("apply-preview-sources.py"))
executor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(executor)

def production_identity():
    p = subprocess.run(["docker", "inspect", "moontv-core"], capture_output=True, text=True, check=True, timeout=10)
    data = json.loads(p.stdout)
    if len(data) != 1:
        raise executor.Rejected("production identity ambiguous")
    c = data[0]
    ports = c["NetworkSettings"]["Ports"].get("3000/tcp") or []
    if c["Name"] != "/moontv-core" or not c["State"]["Running"] or not ports or any(p["HostPort"] != "8080" for p in ports):
        raise executor.Rejected("production identity mismatch")
    return c["Id"]

def request(base, path, body=None, cookie=None):
    if base not in ("http://127.0.0.1:8080", executor.BASE):
        raise executor.Rejected("unexpected endpoint")
    if base.endswith(":8080") and (path, body is None) not in (("/api/login", False), ("/api/admin/config", True)):
        raise executor.Rejected("production mutation refused")
    headers = {"Content-Type": "application/json"}
    if cookie:
        headers["Cookie"] = cookie
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), executor.NoRedirect())
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(), headers=headers)
    with opener.open(req, timeout=15) as response:
        data = response.read(4 * 1024 * 1024 + 1)
        if len(data) > 4 * 1024 * 1024:
            raise executor.Rejected("response too large")
        return json.loads(data)

def login(base, username, password):
    result = request(base, "/api/login", {"username": username, "password": password})
    token = result.get("token")
    if result.get("ok") is not True or not isinstance(token, str) or not token or any(x in token for x in "\r\n;"):
        raise executor.Rejected("login failed or unexpected session")
    return "auth=" + token

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    os.umask(0o077)
    stage = 'host preflight'
    try:
        prod = production_identity()
        preview_id = executor.inspect_preview()
        if prod == preview_id:
            raise executor.Rejected("container identity collision")
        root = Path(executor.ROOT) / "controlled-deploy"
        if not root.is_dir() or not (root / "controller.lock").is_file():
            raise executor.Rejected("existing deployment controller lock required")
        with (root / "controller.lock").open("r+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            print("Only ordinary authorized CMS sources. Close other preview admin sessions before continuing.")
            print("Production login and config GET use normal application APIs; login creates a session and config GET may sync live metadata.")
            stage = "production login"
            user = input("Production administrator username: ").strip()
            cookie = login("http://127.0.0.1:8080", user, getpass.getpass("Production password: "))
            if production_identity() != prod:
                raise executor.Rejected("production container changed")
            stage = "production configuration"
            src = request("http://127.0.0.1:8080", "/api/admin/config", cookie=cookie)
            del cookie
            if src.get("Role") != "owner":
                raise executor.Rejected("production owner required")
            if executor.inspect_preview() != preview_id:
                raise executor.Rejected("preview container changed")
            stage = "preview login"
            raw = subprocess.run(["docker", "inspect", preview_id], capture_output=True,
                                 text=True, check=True, timeout=10)
            records = json.loads(raw.stdout)
            if len(records) != 1 or records[0]["Id"] != preview_id:
                raise executor.Rejected("preview identity changed")
            env = dict(v.split("=", 1) for v in records[0]["Config"]["Env"] if "=" in v)
            if env.get("USERNAME") != "preview" or not env.get("PASSWORD"):
                raise executor.Rejected("preview credentials unavailable")
            if executor.inspect_preview() != preview_id:
                raise executor.Rejected("preview container changed")
            preview = executor.Preview(login(executor.BASE, env["USERNAME"], env["PASSWORD"]))
            del raw, records, env
            print("Preview owner authentication succeeded.")
            if preview.identity != preview_id:
                raise executor.Rejected("preview container changed")
            stage = "preview configuration"
            dst = preview.config()
            stage = "source eligibility"
            candidates = []
            for item in src["Config"]["SourceConfig"]:
                key = item["key"]
                try:
                    executor.prepare.prepare(src, dst, [key])
                except (ValueError, TypeError):
                    continue
                candidates.append(key)
            if not candidates:
                print("NO_ELIGIBLE_NEW_SOURCES: nothing imported")
                return
            print("Eligible ordinary sources (keys only):")
            for i, key in enumerate(candidates, 1):
                print(i, ascii(key))
            stage = "source selection"
            selected = input("Select authorized source numbers separated by spaces (Enter cancels): ").split()
            if not selected:
                print("CANCELLED")
                return
            indices = [int(x) for x in selected]
            if any(i < 1 or i > len(candidates) for i in indices):
                raise executor.Rejected("invalid selection")
            approved = [candidates[i-1] for i in sorted(set(indices))]
            backup_dir = Path(tempfile.mkdtemp(prefix="source-import-", dir=root))
            backup = backup_dir / "preview-before.json"
            stage = "dry run"
            count = executor.apply(preview, src, approved, backup)
            print("DRY_RUN_READY:", count)
            if input("Type IMPORT to add selected sources to preview only: ") != "IMPORT":
                print("CANCELLED")
                return
            if production_identity() != prod or executor.inspect_preview() != preview_id:
                raise executor.Rejected("container changed")
            stage = "preview import"
            count = executor.apply(preview, src, approved, backup, True)
            print("IMPORT_PASS:", count, "Backup:", backup)
            print("Open preview port 18081 and verify search and playback.")
    except executor.Rejected as exc:
        parser.exit(1, str(exc) + "\n")
    except urllib.error.HTTPError as exc:
        parser.exit(1, f"STOP stage={stage} HTTP={exc.code}; no response body logged.\n")
    except (Exception, KeyboardInterrupt) as exc:
        parser.exit(1, f"STOP stage={stage} error_type={type(exc).__name__}; no private values logged.\n")

if __name__ == "__main__":
    main()
