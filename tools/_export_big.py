# -*- coding: utf-8 -*-
import sqlite3, csv
from collections import defaultdict
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
BIG = ["人物与传记", "社会与发展", "旅游与文化", "科技与人工智能", "人文与社会思想", "医学与健康", "政治与外交"]
buckets = defaultdict(list)
for r in c.execute("SELECT id, word, phonetic, pos, meaning, theme FROM words WHERE COALESCE(theme,'')<>''"):
    for p in r["theme"].split(","):
        p = p.strip()
        if p in BIG: buckets[p].append(r)
with open("tools/_big_topics.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["topic", "id", "word", "pos", "meaning", "theme"])
    for k in BIG:
        for r in sorted(buckets[k], key=lambda x: x["word"].lower()):
            w.writerow([k, r["id"], r["word"], r["pos"] or "", r["meaning"] or "", r["theme"]])
        print(k, len(buckets[k]))
