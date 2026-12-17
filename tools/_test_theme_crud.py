# -*- coding: utf-8 -*-
"""话题 CRUD 端到端自测（演示账号登录，全 ASCII 临时名，结束自动清理）。"""
import json
import urllib.request
import urllib.error
import http.cookiejar

BASE = "http://127.0.0.1:5001"
TMP = "_tmp_selftest"
TMP2 = "_tmp_renamed"

cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
opener.open(BASE + "/demo")  # 免密登录，写入 session cookie


def call(method, path, payload=None):
    data = None
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with opener.open(req) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return {"_http": e.code, **json.loads(e.read().decode("utf-8"))}


print("== 1. existing themes ==")
t = call("GET", "/api/themes")
print("themes:", len(t.get("themes", [])))

print("\n== 2. create", TMP)
print(call("POST", "/api/themes", {"name": TMP, "desc": "selftest"}))

print("\n== 3. empty theme detail ==")
d = call("GET", "/api/theme/" + TMP)
print("total=%s desc=%s builtin=%s" % (d.get("total"), d.get("desc"), d.get("builtin")))

print("\n== 4. add effort ==")
print(call("PUT", "/api/theme/%s/words" % TMP, {"words": ["effort"], "mode": "add"}))

print("\n== 5. add draw ==")
print(call("PUT", "/api/theme/%s/words" % TMP, {"words": ["draw"], "mode": "add"}))

print("\n== 6. detail should be 2 words ==")
d2 = call("GET", "/api/theme/" + TMP)
print("total=%s words=%s" % (d2.get("total"), [w["word"] for w in d2.get("words", [])]))

print("\n== 7. rename to", TMP2)
r = call("PUT", "/api/theme/" + TMP, {"name": TMP2, "desc": "renamed"})
print(r)

print("\n== 8. remove effort ==")
print(call("PUT", "/api/theme/%s/words" % TMP2, {"words": ["effort"], "mode": "remove"}))

print("\n== 9. delete renamed theme ==")
print(call("DELETE", "/api/theme/" + TMP2))

print("\n== 10. confirm gone ==")
g = call("GET", "/api/theme/" + TMP2)
print("inaccessible" if g.get("_http") == 404 else g)
