# -*- coding: utf-8 -*-
import sqlite3
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
for t in ["word_senses", "word_defs"]:
    cols = [x[1] for x in c.execute(f"PRAGMA table_info({t})")]
    print(t, cols)
# 看几个明确候选的全部义项
for wid in [1129, 2056, 3036, 4748, 5352, 3772]:
    w = c.execute("SELECT word, meaning, theme FROM words WHERE id=?", (wid,)).fetchone()
    print("\n#", wid, w["word"], "|", w["meaning"], "|", w["theme"])
    for s in c.execute("SELECT * FROM word_senses WHERE word_id=?", (wid,)).fetchall():
        print("   sense:", dict(s))
