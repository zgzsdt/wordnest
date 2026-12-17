# -*- coding: utf-8 -*-
import sqlite3
c = sqlite3.connect("words.db")
print("总条数:", c.execute("SELECT COUNT(*) FROM reading_synonyms").fetchone()[0])
# 完全重复分组
rows = c.execute("""
  SELECT cat, term, zh, note, tone, COUNT(*) n, GROUP_CONCAT(id) ids
  FROM reading_synonyms
  GROUP BY cat, term, zh, note, tone
  HAVING n>1
""").fetchall()
for r in rows:
    print("重复:", dict(zip(["cat","term","zh","note","tone","n","ids"], r)))
# 残留自测/复现
for kw in ["复现", "repro", "_demo", "_自测", "自测短语"]:
    n = c.execute("SELECT COUNT(*) FROM reading_synonyms WHERE term LIKE ? OR cat LIKE ? OR zh LIKE ?",
                  (f"%{kw}%", f"%{kw}%", f"%{kw}%")).fetchone()[0]
    if n: print("残留", kw, n)
