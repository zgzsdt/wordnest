# -*- coding: utf-8 -*-
import sqlite3
c = sqlite3.connect("words.db")
# 删复现条目
c.execute("DELETE FROM reading_synonyms WHERE cat=? OR term=?", ("复现义项", "repro phrase"))
# owe 重复：保留最早一条
rows = c.execute("SELECT id FROM reading_synonyms WHERE cat=? AND term=? ORDER BY id",
                 ("归功于", "owe A to B")).fetchall()
for r in rows[1:]:
    c.execute("DELETE FROM reading_synonyms WHERE id=?", (r[0],))
c.commit()
print("owe 剩余:", c.execute("SELECT COUNT(*) FROM reading_synonyms WHERE cat=? AND term=?",
                            ("归功于", "owe A to B")).fetchone()[0])
print("复现剩余:", c.execute("SELECT COUNT(*) FROM reading_synonyms WHERE cat=? OR term=?",
                            ("复现义项", "repro phrase")).fetchone()[0])
print("总条数:", c.execute("SELECT COUNT(*) FROM reading_synonyms").fetchone()[0])
for r in c.execute("SELECT id,cat,term,tone FROM reading_synonyms WHERE cat=? AND term=?",
                  ("归功于", "owe A to B")):
    print(dict(zip(["id","cat","term","tone"], r)))
