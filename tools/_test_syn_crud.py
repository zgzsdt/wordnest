# -*- coding: utf-8 -*-
"""阅读替换 CRUD + 熟词僻义 tone 端到端自测，结束清理。"""
import json, urllib.request, http.cookiejar, urllib.error

BASE = "http://127.0.0.1:5001"
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
op.open(BASE + "/demo")

def call(method, path, payload=None):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data,
        headers={"Content-Type": "application/json; charset=utf-8"}, method=method)
    try:
        with op.open(req) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return {"_http": e.code, **json.loads(e.read().decode("utf-8"))}

# 1. 新建一条，tone=僻
res = call("POST", "/api/reading-syn", {
    "cat": "_自测僻义组", "term": "_demo_syn", "zh": "自测熟词僻义", "note": "", "tone": "僻"
})
print("新建:", res)
pid = res["id"]

# 2. 拉全量，按 tone=僻 应能筛到
all_rows = call("GET", "/api/reading-syn")
pi = [r for r in all_rows["cats"] for r in r["items"] if r["id"] == pid]
print("入库条目:", pi)
print("僻义计数:", all_rows["tones"].get("僻", 0))

# 3. 编辑：改中文释义 + tone 回中
up = call("PUT", "/api/reading-syn/%d" % pid, {
    "cat": "_自测僻义组", "term": "_demo_syn", "zh": "改后的释义", "note": "x", "tone": "中"
})
print("编辑:", up)
after = call("GET", "/api/reading-syn")
one = [r for r in after["cats"] for r in r["items"] if r["id"] == pid][0]
print("编辑后:", one["zh"], one["tone"])

# 4. 删除
dl = call("DELETE", "/api/reading-syn/%d" % pid)
print("删除:", dl)
final = call("GET", "/api/reading-syn")
gone = any(r["id"] == pid for r in final["cats"] for r in r["items"])
print("已删除:", not gone)
