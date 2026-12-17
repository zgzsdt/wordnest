# -*- coding: utf-8 -*-
import sqlite3
c = sqlite3.connect("words.db")
# 幂等回填：阅读替换条目若词库能精确匹配，补上 word_id
c.execute("""
  UPDATE reading_synonyms SET word_id = (
    SELECT w.id FROM words w WHERE w.word = reading_synonyms.term COLLATE NOCASE LIMIT 1
  )
  WHERE word_id IS NULL
    AND EXISTS (SELECT 1 FROM words w WHERE w.word = reading_synonyms.term COLLATE NOCASE)
""")
c.commit()
left = c.execute("""
  SELECT COUNT(*) FROM reading_synonyms s
  LEFT JOIN words w ON w.word = s.term COLLATE NOCASE
  WHERE s.word_id IS NULL AND w.id IS NOT NULL
""").fetchone()[0]
print("回填后仍可匹配但未挂:", left)
for r in c.execute("SELECT id, term, word_id FROM reading_synonyms WHERE term IN ('deed','acute') ORDER BY id"):
    print(dict(zip(["id","term","word_id"], r)))
