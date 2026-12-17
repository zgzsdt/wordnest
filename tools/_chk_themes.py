# -*- coding: utf-8 -*-
import sqlite3
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
rows = c.execute("""
  SELECT COALESCE(theme, '(未分类)') theme, COUNT(*) n
  FROM words GROUP BY theme ORDER BY n DESC
""").fetchall()
for r in rows:
    print(f"{r['n']:>5}  {r['theme']}")
print("总词数:", c.execute("SELECT COUNT(*) FROM words").fetchone()[0])
# themes 登记表
try:
    t = c.execute("SELECT id, name, desc, builtin, sort FROM themes ORDER BY sort, id").fetchall()
    print("---- themes 表 ----")
    for r in t:
        print(dict(r))
except Exception as e:
    print("themes 表:", e)
