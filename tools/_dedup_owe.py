# -*- coding: utf-8 -*-
import sqlite3
c = sqlite3.connect("words.db")
# 找出完全重复的 owe A to B 条目，保留最早一条，删后面的
rows = c.execute(
    "SELECT id, cat, term, zh, note, tone FROM reading_synonyms "
    "WHERE cat=? AND term=? ORDER BY id", ("归功于", "owe A to B")
).fetchall()
print("重复条目:", rows)
keep = rows[0][0]
for r in rows[1:]:
    c.execute("DELETE FROM reading_synonyms WHERE id=?", (r[0],))
    print("删除重复 id:", r[0])
c.commit()
print("保留 id:", keep)
print("剩余条数:", c.execute("SELECT COUNT(*) FROM reading_synonyms").fetchone()[0])
