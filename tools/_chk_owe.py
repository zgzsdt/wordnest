# -*- coding: utf-8 -*-
import sqlite3
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
rows = c.execute(
    "SELECT id, cat, term, zh, note, tone, word_id FROM reading_synonyms "
    "WHERE term LIKE '%owe%' OR cat LIKE '%归功%' OR zh LIKE '%结果%'"
).fetchall()
for r in rows:
    print(dict(r))
print("---- 总条数 ----")
print(c.execute("SELECT COUNT(*) FROM reading_synonyms").fetchone()[0])
