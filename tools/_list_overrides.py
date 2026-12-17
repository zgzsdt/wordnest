import sqlite3
c = sqlite3.connect("words.db")
for r in c.execute("""
  select o.word_id, w.word, w.theme, o.themes from theme_overrides o
  join words w on w.id=o.word_id order by w.word
"""):
    print(f"  {r[1]:<16} theme={str(r[2]):<26} override={r[3]}")
c.close()