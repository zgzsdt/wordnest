# -*- coding: utf-8 -*-
import sqlite3, sys
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
topic = sys.argv[1] if len(sys.argv) > 1 else "人物与传记"
rows = c.execute("""
  SELECT word, meaning, pos FROM words WHERE ','||theme||',' LIKE ?
  ORDER BY word COLLATE NOCASE""", ("%,"+topic+",%",)).fetchall()
for r in rows:
    print(f"{r['word']:<16} | {(r['pos'] or ''):<10} | {(r['meaning'] or '')[:36]}")
print("总数:", len(rows))
