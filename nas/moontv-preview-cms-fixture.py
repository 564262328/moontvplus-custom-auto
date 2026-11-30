#!/usr/bin/env python3
"""Isolated, read-only Apple CMS JSON fixture for MoonTVPlus preview testing.

Only public sample media. No access to the MoonTV databases, secrets, or
production containers. This intentionally is NOT a movie source catalogue.
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

CATALOG = [
    {
        "vod_id": "apple-bipbop",
        "vod_name": "Apple HLS 播放测试片",
        "vod_pic": "",
        "vod_year": "",
        "vod_remarks": "Apple 官方公开测试流",
        "vod_content": "Apple HLS 演示片段，用于播放器和码率检测验证，并非商业电影。",
        "vod_play_from": "Apple HLS",
        "vod_play_url": "测试播放$https://devstreaming-cdn.apple.com/videos/streaming/examples/img_bipbop_adv_example_ts/master.m3u8",
        "type_id": 1,
        "type_name": "电影",
    },
    {
        "vod_id": "blender-bbb",
        "vod_name": "Big Buck Bunny 大雄兔",
        "vod_pic": "",
        "vod_year": "2008",
        "vod_remarks": "720p H.264 · 10 秒测试片段",
        "vod_content": "Blender Foundation 2008 年 CC BY 3.0 动画短片；此处使用第三方提供的 720p H.264、10 秒、约 1 MB 的片段进行 MP4 播放测试。",
        "vod_play_from": "Blender",
        "vod_play_url": "720p · 10秒$https://test-videos.co.uk/vids/bigbuckbunny/mp4/h264/720/Big_Buck_Bunny_720_10s_1MB.mp4",
        "type_id": 1,
        "type_name": "电影",
    },
]

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlsplit(self.path)
        if parsed.path not in ("/", "/api", "/api.php", "/provide/vod"):
            self.respond({"error": "not found"}, 404)
            return
        params = parse_qs(parsed.query)
        ac = params.get("ac", ["list"])[0]
        keyword = params.get("wd", [""])[0].strip().casefold()
        requested_ids = [value for value in params.get("ids", [""])[0].split(",") if value]
        category = params.get("t", [""])[0]
        # MoonTVPlus uses ac=videolist&ids=... to retrieve a single detail.
        # Treat ids as authoritative even when ac is "videolist", otherwise
        # returning the entire catalogue silently opens the first video.
        if requested_ids:
            videos = [v for v in CATALOG if v["vod_id"] in requested_ids]
        elif ac == "detail":
            videos = []
        elif ac in ("list", "videolist"):
            videos = [v for v in CATALOG if keyword in v["vod_name"].casefold()]
            if category and category != "1":
                videos = []
        else:
            self.respond({"code": 0, "msg": "unsupported action"}, 400)
            return
        page = 1
        try:
            page = max(1, int(params.get("pg", ["1"])[0]))
        except ValueError:
            pass
        size = 20
        total = len(videos)
        videos = videos[(page - 1) * size : page * size]
        self.respond({
            "code": 1,
            "msg": "ok",
            "page": page,
            "pagecount": (total + size - 1) // size,
            "limit": size,
            "total": total,
            "class": [{"type_id": 1, "type_name": "测试电影"}],
            "list": videos,
        })

    def respond(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        # Avoid leaking query-string content into logs.
        print("CMS request served", flush=True)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
