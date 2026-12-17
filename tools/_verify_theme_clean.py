# -*- coding: utf-8 -*-
import sqlite3, re
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

# 1. 不能有任何 _tmp 残留
leftover = [r[0] for r in c.execute("select name from themes where substr(name,1,1)='_'")]
print("themes 残留:", leftover)

# 2. words.theme / override 里不能残留临时名
for w in c.execute("select id, word, theme from words where theme like '%_tmp%'"):
    print("words 残留:", w["word"], w["theme"])
for w in c.execute("select word_id, themes from theme_overrides where themes like '%_tmp%'"):
    print("override 残留:", w["word_id"], w["themes"])

# 3. effort / draw 原话题归属完好
for word in ("effort", "draw"):
    r = c.execute("select word, theme from words where word=?", (word,)).fetchone()
    print(word, "->", r["theme"])

print("话题总数:", c.execute("select count(*) from themes").fetchone()[0])
c.close()
