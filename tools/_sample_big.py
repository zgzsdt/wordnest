# -*- coding: utf-8 -*-
import sqlite3
from collections import defaultdict
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
buckets = defaultdict(list)
for r in c.execute("SELECT word, meaning, theme, pos FROM words WHERE COALESCE(theme,'')<>''"):
    for p in r["theme"].split(","):
        p = p.strip()
        if p: buckets[p].append(r)
for k in ["人物与传记", "社会与发展", "旅游与文化", "科技与人工智能", "人文与社会思想"]:
    rs = buckets[k]
    print("\n==== %s（%d）====" % (k, len(rs)))
    for r in rs[:25]:
        print("  ", r["word"], "|", (r["meaning"] or "")[:28])
