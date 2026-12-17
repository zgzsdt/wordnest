# -*- coding: utf-8 -*-
"""验证：新建词条带话题入库，保存后归属正确；结束删除测试词。"""
import json, urllib.request, http.cookiejar, sqlite3, os

BASE = "http://127.0.0.1:5001"
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
op.open(BASE + "/demo")

def call(method, path, payload=None):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data,
        headers={"Content-Type": "application/json; charset=utf-8"}, method=method)
    with op.open(req) as r:
        return json.loads(r.read().decode("utf-8"))

# 1. 新建词条，预挂「人物与传记」
res = call("POST", "/api/word", {
    "word": "_demo_crud", "phonetic": "", "pos": "n.", "meaning": "自测临时词",
    "level": "考研", "themes": ["人物与传记"],
    "senses": [{"sense_no": 1, "pos": "n.", "meaning": "自测临时词", "example": "", "example_zh": ""}]
})
print("新建:", res)
wid = res["id"]

# 2. 查库归属
c = sqlite3.connect("words.db")
r = c.execute("select word, theme from words where id=?", (wid,)).fetchone()
print("入库归属:", r)
ov = c.execute("select themes from theme_overrides where word_id=?", (wid,)).fetchone()
print("override:", ov)

# 3. 清理测试词
c.execute("delete from words where id=?", (wid,))
c.execute("delete from theme_overrides where word_id=?", (wid,))
c.commit()
print("清理后残留:", c.execute("select count(*) from words where word='_demo_crud'").fetchone()[0])
c.close()
