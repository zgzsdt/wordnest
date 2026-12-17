# -*- coding: utf-8 -*-
import sqlite3
from collections import defaultdict
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
BIG = ["人物与传记", "社会与发展", "旅游与文化", "科技与人工智能", "人文与社会思想", "医学与健康", "政治与外交"]
odd = defaultdict(list)
for r in c.execute("SELECT id, word, pos, meaning, theme FROM words WHERE COALESCE(theme,'')<>''"):
    if any(p.strip() in BIG for p in r["theme"].split(",")):
        pos = r["pos"] or ""
        if not pos or pos in ("adj.", "n.", "v.", "adj", "n", "v") or len(pos) < 3:
            odd[pos or "(空)"].append((r["id"], r["word"], r["meaning"], r["theme"]))
for pos, rs in odd.items():
    print(f"\n== {pos}（{len(rs)}）==")
    for x in rs:
        print("  ", x)
