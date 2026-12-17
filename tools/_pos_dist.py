# -*- coding: utf-8 -*-
import sqlite3
from collections import defaultdict, Counter
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
BIG = ["人物与传记", "社会与发展", "旅游与文化", "科技与人工智能", "人文与社会思想", "医学与健康", "政治与外交"]
for topic in BIG:
    rows = c.execute("SELECT word, pos, meaning FROM words WHERE ','||theme||',' LIKE ?",
                     ("%,"+topic+",%",)).fetchall()
    cnt = Counter((r["pos"] or "(空)") for r in rows)
    print("\n==== %s（%d）====" % (topic, len(rows)))
    for p, n in cnt.most_common():
        print(f"  {n:>4}  {p}")
