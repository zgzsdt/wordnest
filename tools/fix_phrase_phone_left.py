# -*- coding: utf-8 -*-
"""最后 17 个词组音标：缺的词先有道查，查不到按标准音标手填。"""
import json
import re
import sqlite3
import urllib.parse
import urllib.request

DB = r'C:\Users\27916\Desktop\求职\第一个项目——英语单词\words.db'
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row

HAND = {"a": "ə", "an": "ən", "etc": ""}
MANUAL = {
    "the tarmac": "/ðə ˈtɑːmæk/",
    "the underside": "/ðə ˈʌndəsaɪd/",
    "the seashore": "/ðə ˈsiːʃɔː(r)/",
    "the seaside": "/ðə ˈsiːsaɪd/",
    "the occult": "/ðə ˈɒkʌlt/",
    "the metro": "/ðə ˈmetrəʊ/",
    "the waterfront": "/ðə ˈwɔːtəfrʌnt/",
    "the waterside": "/ðə ˈwɔːtəsaɪd/",
    "the percussion": "/ðə pəˈkʌʃn/",
    "be slumped": "/bi slʌmpt/",
    "codeine etc": "/ˈkəʊdiːn/",
    "managing director": "/ˈmænɪdʒɪŋ dəˈrektə/",
    "feign interest": "/feɪn ˈɪntrəst/",
    "go downhill": "/ɡəʊ ˌdaʊnˈhɪl/",
}

cache = {}


def ydz(w):
    if w in cache:
        return cache[w]
    u = "https://dict.youdao.com/jsonapi?q=" + urllib.parse.quote(w)
    p = ""
    try:
        d = json.loads(urllib.request.urlopen(urllib.request.Request(
            u, headers={"User-Agent": "Mozilla/5.0"}), timeout=15).read().decode("utf-8"))
        ec = d.get("ec") or {}
        if isinstance(ec, dict):
            p = ec.get("ukphone") or ec.get("usphone") or ""
    except Exception:
        p = ""
    cache[w] = (p or "").strip("/")
    return cache[w]


def first(ph):
    p = (ph or "").strip()
    p = re.split(r"\s*[;；]\s*", p)[0].strip().strip("/").strip() if p else ""
    return p


def phone(tk):
    if tk.lower() in HAND:
        return HAND[tk.lower()]
    cands = [tk]
    if len(tk) > 3 and tk.lower().endswith("s"):
        cands.append(tk[:-1])
        if tk.lower().endswith("ies"):
            cands.append(tk[:-3] + "y")
        if tk.lower().endswith("es"):
            cands.append(tk[:-2])
    if tk.lower().endswith("ing"):
        cands.append(tk[:-3])
    for c in cands:
        r = con.execute("SELECT phonetic FROM words WHERE word=? COLLATE NOCASE LIMIT 1", (c,)).fetchone()
        p = first(r["phonetic"]) if r else ""
        if p:
            return p
    return ydz(tk)


rows = con.execute("SELECT id, word, phonetic FROM words WHERE source='phrase' "
                   "AND phonetic LIKE '%;%'").fetchall()
print("还剩 %d 个" % len(rows))
for r in rows:
    v = MANUAL.get(r["word"])
    if not v:
        parts = []
        good = True
        for tk in re.findall(r"[A-Za-z][A-Za-z'\-]*", r["word"]):
            p = phone(tk)
            if p:
                parts.append(p)
            elif tk.lower() != "etc":
                good = False
                break
        v = "/" + " ".join(parts) + "/" if good and parts else ""
    if v:
        con.execute("UPDATE words SET phonetic=? WHERE id=?", (v, r["id"]))
        print("   %-24s → %s" % (r["word"], v))
    else:
        print("   %-24s 还是拼不出：%s" % (r["word"], r["phonetic"]))
con.commit()
print("带分号残留：", con.execute("SELECT COUNT(*) FROM words WHERE phonetic LIKE '%;%'").fetchone()[0])
print("空音标：", con.execute("SELECT COUNT(*) FROM words WHERE TRIM(COALESCE(phonetic,''))=''").fetchone()[0])