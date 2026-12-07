#!/usr/bin/env python3
"""Offline preparation only. Never connects to either application or database."""
import argparse
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

def prepare(source, target, approved):
    def config(value):
        if not isinstance(value, dict):
            raise ValueError("invalid config")
        value = value.get("Config", value)
        if not isinstance(value, dict) or not isinstance(value.get("SourceConfig"), list):
            raise ValueError("missing SourceConfig")
        if not isinstance(value.get("SpecialSourceApis"), list):
            raise ValueError("missing explicit special-source classification")
        if any(not isinstance(k, str) for k in value["SpecialSourceApis"]):
            raise ValueError("invalid classification")
        return value
    src, dst = config(source), config(target)
    excluded = set(src["SpecialSourceApis"]) | set(dst["SpecialSourceApis"])
    def index(cfg):
        result = {}
        for item in cfg["SourceConfig"]:
            if not isinstance(item, dict) or not isinstance(item.get("key"), str):
                raise ValueError("invalid source entry")
            key = item["key"]
            if key in result:
                raise ValueError("duplicate source key")
            result[key] = item
        return result
    existing, candidates = index(dst), index(src)
    operations = []
    for key in sorted(set(approved)):
        if key in excluded or key in ("openlist", "xiaoya") or key.startswith(("emby", "tvbox:")):
            raise ValueError("excluded source requested")
        item = candidates.get(key)
        if not item or item.get("disabled") is not False:
            raise ValueError("missing or disabled source")
        if key in existing:
            raise ValueError("target key already exists; no overwrite")
        if item.get("proxyMode"):
            raise ValueError("proxy-dependent source requires separate review")
        name, api, detail = item.get("name"), item.get("api"), item.get("detail")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("invalid source name")
        for url in (api, detail):
            if url is None or url == "":
                continue
            if not isinstance(url, str):
                raise ValueError("invalid URL")
            p = urlsplit(url)
            if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password or p.query or p.fragment:
                raise ValueError("URL requires separate review")
        if not api:
            raise ValueError("missing API URL")
        if any(e.get("api") == api for e in existing.values()) or any(e["api"] == api for e in operations):
            raise ValueError("duplicate API URL")
        op = {"action": "add", "key": key, "name": name, "api": api}
        if detail:
            op["detail"] = detail
        operations.append(op)
    return operations

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--approve-key", action="append", required=True,
                        help="Explicitly reviewed, authorized ordinary source key")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        ops = prepare(json.loads(args.source.read_text()), json.loads(args.target.read_text()), args.approve_key)
        fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(ops, f, ensure_ascii=False, indent=2)
        print("Prepared operations:", len(ops), "(offline only; nothing imported)")
    except (OSError, ValueError, TypeError) as exc:
        # Never print exported configuration or URL values.
        parser.exit(1, "Preparation rejected; inspect local inputs privately.\n")

if __name__ == "__main__":
    main()
