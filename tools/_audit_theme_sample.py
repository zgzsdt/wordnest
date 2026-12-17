# -*- coding: utf-8 -*-
import sqlite3
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
# 表结构
cols = c.execute("PRAGMA table_info(words)").fetchall()
print("words 字段:", [col["name"] for col in cols])
print("总词数:", c.execute("SELECT COUNT(*) FROM words").fetchone()[0])
print("已挂话题:", c.execute("SELECT COUNT(*) FROM words WHERE COALESCE(theme,'')<>''").fetchone()[0])
print("未分类:", c.execute("SELECT COUNT(*) FROM words WHERE COALESCE(theme,'')=''").fetchone()[0])
# 每个话题（拆分复合标签）抽样 3 条看义项
from collections import defaultdict
buckets = defaultdict(list)
for r in c.execute("SELECT word, meaning, theme, pos FROM words WHERE COALESCE(theme,'')<>''"):
    for p in r["theme"].split(","):
        if p: buckets[p].append(r)
for k in sorted(buckets, key=lambda x: -len(buckets[x])):
    print("\n==== %s（%d）====" % (k, len(buckets[k])))
    for r in buckets[k][:3]:
        print("  ", r["word"], "|", (r["meaning"] or "")[:40], "|", r["theme"])
