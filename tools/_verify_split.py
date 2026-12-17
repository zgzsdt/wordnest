# -*- coding: utf-8 -*-
import sqlite3
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
BIG = ["人物与传记", "社会与发展", "旅游与文化", "科技与人工智能", "人文与社会思想", "医学与健康", "政治与外交"]

residual, dup = [], []
for r in c.execute("SELECT id, word, theme FROM words WHERE COALESCE(theme,'')<>''"):
    parts = [p.strip() for p in (r["theme"].split(",")) if p.strip()]
    if len(parts) != len(set(parts)):
        dup.append((r["id"], r["word"], r["theme"]))
    for p in parts:
        if p in BIG:
            residual.append((r["id"], r["word"], r["theme"]))
print("残留父话题段:", len(residual), " 重复段:", len(dup))
for x in residual[:10]: print("  残留:", x)
for x in dup[:10]: print("  重复:", x)

reg = [r["name"] for r in c.execute("SELECT name FROM themes ORDER BY name")]
print("\nthemes 登记数:", len(reg), " 父话题仍在:", [b for b in BIG if b in reg])

cnt = {}
for r in c.execute("SELECT theme FROM words WHERE COALESCE(theme,'')<>''"):
    for p in r["theme"].split(","):
        p = p.strip()
        if p: cnt[p] = cnt.get(p, 0) + 1
child = {k: v for k, v in cnt.items() if "·" in k}
print("子话题数:", len(child), " 已挂词次:", sum(child.values()))
groups = {}
for k in child:
    groups.setdefault(k.split("·")[0], []).append((k, child[k]))
for g, rs in groups.items():
    print(f"\n{g}（{len(rs)} 类，{sum(v for _,v in rs)} 词）")
    for k, v in sorted(rs, key=lambda x: -x[1]):
        print(f"   {v:>4}  {k}")
