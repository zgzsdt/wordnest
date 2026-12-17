# -*- coding: utf-8 -*-
"""收尾三处：把写坏的两个词组改名，再把还空着的音标手填。"""
import sqlite3
import urllib.parse
import urllib.request
import json
import re

DB = r'C:\Users\27916\Desktop\求职\第一个项目——英语单词\words.db'
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row

# 1) be exemptfrom → be exempt from（全库同改：words / reading_synonyms.term / word_synonyms.syn_word）
OLD, NEW = "be exemptfrom", "be exempt from"
print("改名 %s → %s" % (OLD, NEW))
con.execute("UPDATE words SET word=? WHERE word=?", (NEW, OLD))
con.execute("UPDATE reading_synonyms SET term=? WHERE term=?", (NEW, OLD))
con.execute("UPDATE word_synonyms SET syn_word=? WHERE lower(syn_word)=lower(?)", (NEW, OLD))
con.commit()

# 2) 还缺音标的三个：能查的查，查不到的按标准音标手填
def ydz(w):
    u = "https://dict.youdao.com/jsonapi?q=" + urllib.parse.quote(w)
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
    return ""

MANUAL = {"the girls": "/ðə ɡɜːlz/", "a ten-pence": "/ə ˈtenpəns/"}

def synth(p):
    parts = []
    for tk in re.findall(r"[A-Za-z][A-Za-z'\-]*", p):
        r = con.execute("SELECT phonetic FROM words WHERE word=? COLLATE NOCASE LIMIT 1", (tk,)).fetchone()
        ph = (r["phonetic"] or "").strip().strip("/") if r else ""
        if not ph:
            ph = ydz(tk).strip("/")
        if not ph:
            return ""
        parts.append(ph)
    return "/" + " ".join(parts) + "/"

for r in con.execute("SELECT word FROM words WHERE TRIM(COALESCE(phonetic,''))=''").fetchall():
    p = r["word"]
    v = MANUAL.get(p) or synth(p)
    if v:
        con.execute("UPDATE words SET phonetic=? WHERE word=?", (v, p))
        print("  补 %-22s %s" % (p, v))
con.commit()

left = con.execute("SELECT word FROM words WHERE TRIM(COALESCE(phonetic,''))=''").fetchall()
print("全库仍无音标的词：%d 个 %s" % (len(left), [x["word"] for x in left]))