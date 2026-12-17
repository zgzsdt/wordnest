import sqlite3
c = sqlite3.connect("words.db")
print("== theme_overrides 表结构 ==")
print(c.execute("select sql from sqlite_master where name='theme_overrides'").fetchone()[0])
print("\n== 历史相关词在 theme_overrides 里的覆盖 ==")
rows = c.execute("""
  select o.word_id, w.word, o.themes from theme_overrides o
  join words w on w.id=o.word_id
  where w.word in ('ancient','antique','civilisation','civilise','convention','culture','custom',
  'dynasty','feudal','heritage','historic','historical','history','medieval','memorial',
  'primitive','renaissance','taboo','thanksgiving','tradition','festival','monument','museum',
  'archeology','commemorate','excavate','legacy','origin','originate','barbaric','memento','anniversary')
""").fetchall()
for r in rows:
    print("  ", r)
print("  共", len(rows), "条覆盖")
print("\n== 全库 override 总数 ==", c.execute("select count(*) from theme_overrides").fetchone()[0])
c.close()