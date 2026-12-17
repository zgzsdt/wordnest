# -*- coding: utf-8 -*-
"""补词组音标：词组里缺音标的单词，一个个去有道取，取到就顺手给词库里的同名单词补上。"""
import json, re, sqlite3, urllib.parse, urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

DB = r'C:\Users\27916\Desktop\求职\第一个项目——英语单词\words.db'
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row


def ydz(word):
    u = "https://dict.youdao.com/jsonapi?q=" + urllib.parse.quote(word)
    try:
        d = json.loads(urllib.request.urlopen(urllib.request.Request(
            u, headers={"User-Agent": "Mozilla/5.0"}), timeout=15).read().decode("utf-8"))
    except Exception:
        return ""
    ec = d.get("ec") or {}
    if isinstance(ec, dict):
        ph = ec.get("ukphone") or ec.get("usphone") or ""
        if ph:
            return ph.strip("/")
        for wd in (ec.get("word") or []):
            ph = wd.get("ukphone") or wd.get("usphone") or ""
            if ph:
                return ph.strip("/")
    return ""


phrases = [r["word"] for r in con.execute(
    "SELECT word FROM words WHERE source='phrase' AND TRIM(COALESCE(phonetic,''))=''")]
tokens = []
for p in phrases:
    tokens += re.findall(r"[A-Za-z][A-Za-z'\-]*", p)
tokens = sorted(set(t for t in tokens))

need = []
for t in tokens:
    r = con.execute("SELECT phonetic FROM words WHERE word=? COLLATE NOCASE LIMIT 1", (t,)).fetchone()
    if not r or not (r["phonetic"] or "").strip():
        need.append(t)
print("缺音标的单词 %d 个" % len(need))

with ThreadPoolExecutor(6) as ex:
    got = dict(zip(need, ex.map(ydz, need)))

ok = {t: p for t, p in got.items() if p}
print("有道取到 %d 个，仍缺 %d 个：%s" % (len(ok), len(got) - len(ok),
                                    ",".join(t for t, p in got.items() if not p)))

# 词库里已有但音标空着的单词，顺手补
fixed = 0
for t, p in ok.items():
    rows = con.execute("SELECT id FROM words WHERE word=? COLLATE NOCASE "
                       "AND TRIM(COALESCE(phonetic,''))=''", (t,)).fetchall()
    for r in rows:
        con.execute("UPDATE words SET phonetic=? WHERE id=?", ("/%s/" % p, r["id"]))
        fixed += 1
print("顺手补上单词音标 %d 个" % fixed)

# 重新拼词组音标
def synth(p, ph):
    parts = []
    for tk in re.findall(r"[A-Za-z][A-Za-z'\-]*", p):
        if tk in ok and ok[tk]:
            parts.append(ok[tk]); continue
        r = con.execute("SELECT phonetic FROM words WHERE word=? COLLATE NOCASE LIMIT 1", (tk,)).fetchone()
        x = (r["phonetic"] or "").strip().strip("/") if r else ""
        if not x:
            return ""
        parts.append(x)
    return "/" + " ".join(parts) + "/"

done = 0
for p in phrases:
    v = synth(p, ok)
    if v:
        con.execute("UPDATE words SET phonetic=? WHERE word=? AND source='phrase'", (v, p))
        done += 1
con.commit()
left = con.execute("SELECT COUNT(*) FROM words WHERE source='phrase' AND TRIM(COALESCE(phonetic,''))=''").fetchone()[0]
print("词组补上音标 %d 个，仍缺 %d 个" % (done, left))
for r in con.execute("SELECT word FROM words WHERE source='phrase' AND TRIM(COALESCE(phonetic,''))=''"):
    print("   仍缺：", r["word"])