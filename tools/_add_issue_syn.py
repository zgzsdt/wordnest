# -*- coding: utf-8 -*-
"""在阅读替换「熟词僻义」下补 issue = 问题。"""
import json, urllib.request, http.cookiejar, urllib.error

BASE = "http://127.0.0.1:5001"
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
op.open(BASE + "/demo")

payload = {"cat": "问题", "term": "issue", "zh": "问题", "note": "", "tone": "僻"}
req = urllib.request.Request(BASE + "/api/reading-syn",
    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
    headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
try:
    with op.open(req) as r:
        print("新建:", json.loads(r.read().decode("utf-8")))
except urllib.error.HTTPError as e:
    print("失败:", e.code, e.read().decode("utf-8"))
