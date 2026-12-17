# -*- coding: utf-8 -*-
import sqlite3
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
rows = c.execute("SELECT id, cat, term, zh, word_id, tone FROM reading_synonyms WHERE term LIKE '%deed%'").fetchall()
for r in rows:
    print("阅读替换:", dict(r))
# 词库里是否有 deed
w = c.execute("SELECT id, word, phonetic, meaning FROM words WHERE word LIKE '%deed%'").fetchall()
print("词库 deed 相关:")
for r in w:
    print(dict(r))
