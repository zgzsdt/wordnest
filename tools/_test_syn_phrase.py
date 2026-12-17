# -*- coding: utf-8 -*-
"""短语翻译 tone=短 入库/筛选/删除自测，结束清理。"""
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

res = call("POST", "/api/reading-syn", {
    "cat": "_自测短语", "term": "carry out", "zh": "执行；实施", "note": "", "tone": "短"
})
print("新建:", res)
pid = res["id"]
all_rows = call("GET", "/api/reading-syn")
print("短语翻译计数:", all_rows["tones"].get("短", 0))

dl = call("DELETE", "/api/reading-syn/%d" % pid)
print("删除:", dl)
final = call("GET", "/api/reading-syn")
print("已清理:", not any(r["id"] == pid for r in final["cats"] for r in r["items"]))

# 非法 tone 拦截
bad = call("POST", "/api/reading-syn", {"cat": "x", "term": "y", "tone": "z"})
print("非法 tone:", bad.get("_http"), bad.get("msg"))
