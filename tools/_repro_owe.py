# -*- coding: utf-8 -*-
"""复现用户那条 owe A to B 提交，看后端返回什么；测完删除。"""
import json, urllib.request, http.cookiejar, urllib.error

BASE = "http://127.0.0.1:5001"
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
op.open(BASE + "/demo")

payload = {"cat": "归功于", "term": "owe A to B", "zh": "A是结果B是原因", "note": "", "tone": ""}
data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
req = urllib.request.Request(BASE + "/api/reading-syn", data=data,
    headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
try:
    with op.open(req) as r:
        print("HTTP", r.status, r.read().decode("utf-8"))
except urllib.error.HTTPError as e:
    print("HTTP", e.code, e.read().decode("utf-8"))

# 清理：删掉本次复现产生的（保留最早 9727）
import sqlite3
c = sqlite3.connect("words.db")
for r in c.execute("SELECT id FROM reading_synonyms WHERE cat=? AND term=? ORDER BY id",
                   ("归功于", "owe A to B")).fetchall():
    pass
rows = c.execute("SELECT id FROM reading_synonyms WHERE cat=? AND term=? ORDER BY id",
                 ("归功于", "owe A to B")).fetchall()
for r in rows[1:]:
    c.execute("DELETE FROM reading_synonyms WHERE id=?", (r[0],))
c.commit()
print("清理后剩余:", c.execute("SELECT COUNT(*) FROM reading_synonyms WHERE cat=? AND term=?",
                               ("归功于", "owe A to B")).fetchone()[0])
