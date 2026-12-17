# -*- coding: utf-8 -*-
import sqlite3
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
IDS = [1129,2056,3378,3409,2723,5352,3036,4748,3772,1637,1603,431,969,2138,
       2408,2928,3471,4965,5310,2098,4551,5171,5698,1951,3077,4792,4986]
print("== 改动后逐条核对 ==")
for wid in IDS:
    r = c.execute("SELECT word, theme FROM words WHERE id=?", (wid,)).fetchone()
    print(f"#{wid} {r['word']}: {r['theme']}")

# 一致性检查：拆分后有无重复、空段
bad = 0
for r in c.execute("SELECT id, word, theme FROM words WHERE COALESCE(theme,'')<>''"):
    parts = [p.strip() for p in r["theme"].split(",") if p.strip()]
    if len(parts) != len(set(parts)):
        print("重复话题:", r["id"], r["word"], r["theme"]); bad += 1
print("重复话题异常条数:", bad)

print("\n== 各话题词数（拆分计数）==")
cnt = {}
for r in c.execute("SELECT theme FROM words WHERE COALESCE(theme,'')<>''"):
    for p in r["theme"].split(","):
        p = p.strip()
        if p: cnt[p] = cnt.get(p, 0) + 1
for k, v in sorted(cnt.items(), key=lambda x: -x[1]):
    print(f"{v:>5}  {k}")
print("已挂话题:", c.execute("SELECT COUNT(*) FROM words WHERE COALESCE(theme,'')<>''").fetchone()[0])
