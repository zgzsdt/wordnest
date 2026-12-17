# -*- coding: utf-8 -*-
"""词组的音标再拼一次，这次把复数/冠词/etc 也算上。

上次留下的 39 个是 the lads、a lot、smoke etc 这类：里面 a / an / etc / 复数词
在词库里没有独立词条，拼不出来。这次：
  a → /ə/，an → /ən/，the → 库里有的读音，etc → 直接跳过不算
  复数（lads / strings / notes / dailies）先试原词，再试去 s / ies→y
拼不出来的最后再手工补。
"""
import re
import sqlite3

DB = r'C:\Users\27916\Desktop\求职\第一个项目——英语单词\words.db'
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row

HAND = {"a": "ə", "an": "ən", "etc": "", "may": "meɪ", "not": "nɒt"}


def first(ph):
    p = (ph or "").strip()
    if not p:
        return ""
    p = re.split(r"\s*[;；]\s*", p)[0].strip().strip("/").strip()
    return p


def phone(tk):
    """单词音标；找不到就按复数/词形还原再试一次。"""
    cands = [tk]
    if tk.lower() in HAND:
        return HAND[tk.lower()]
    if len(tk) > 3 and tk.lower().endswith("s"):
        cands.append(tk[:-1])
        if tk.lower().endswith("ies"):
            cands.append(tk[:-3] + "y")
        if tk.lower().endswith("es"):
            cands.append(tk[:-2])
    for c in cands:
        r = con.execute("SELECT phonetic FROM words WHERE word=? COLLATE NOCASE LIMIT 1", (c,)).fetchone()
        p = first(r["phonetic"]) if r else ""
        if p:
            return p
    return ""


rows = con.execute("SELECT id, word, phonetic FROM words WHERE source='phrase' "
                   "AND phonetic LIKE '%;%'").fetchall()
print("要重拼的词组 %d 个" % len(rows))
ok = bad = 0
for r in rows:
    parts = []
    good = True
    for tk in re.findall(r"[A-Za-z][A-Za-z'\-]*", r["word"]):
        p = phone(tk)
        if p:
            parts.append(p)
        elif tk.lower() != "etc":
            good = False
            break
    if good and parts:
        v = "/" + " ".join(parts) + "/"
        con.execute("UPDATE words SET phonetic=? WHERE id=?", (v, r["id"]))
        ok += 1
        print("   %-24s → %s" % (r["word"], v))
    else:
        bad += 1
        print("   %-24s 拼不出（原：%s）" % (r["word"], r["phonetic"]))
con.commit()
print("重拼 %d 个，仍拼不出 %d 个" % (ok, bad))