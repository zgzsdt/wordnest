# -*- coding: utf-8 -*-
import sqlite3
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
# 阅读替换里没挂词库、但词库能精确匹配上的条目
rows = c.execute("""
  SELECT s.id, s.term, s.word_id, w.id AS wid, w.word, w.meaning
  FROM reading_synonyms s
  LEFT JOIN words w ON w.word = s.term COLLATE NOCASE
  WHERE s.word_id IS NULL AND w.id IS NOT NULL
""").fetchall()
print("可回填条数:", len(rows))
for r in rows[:50]:
    print(dict(r))
