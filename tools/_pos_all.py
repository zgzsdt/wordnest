# -*- coding: utf-8 -*-
import sqlite3
from collections import Counter
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
cnt = Counter()
for r in c.execute("SELECT pos FROM words WHERE COALESCE(theme,'')<>''"):
    cnt[r["pos"] or "(空)"] += 1
for p, n in cnt.most_common():
    print(f"{n:>4}  {p}")
print("pos 标签总数:", len(cnt))
