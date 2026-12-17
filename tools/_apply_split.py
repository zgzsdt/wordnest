# -*- coding: utf-8 -*-
"""把 7 个大话题按 pos 拆成「父话题·子类」并列子话题；删除父话题登记。
dry-run 默认；COMMIT=1 写库并同步 theme_overrides。"""
import os, sqlite3, sys
from collections import defaultdict, Counter

DB = "words.db"
COMMIT = os.environ.get("COMMIT") == "1"
BIG = ["人物与传记", "社会与发展", "旅游与文化", "科技与人工智能", "人文与社会思想", "医学与健康", "政治与外交"]
BAD_POS = {"", "adj.", "n.", "v.", "adj", "n", "v"}

def norm_pos(p):
    p = (p or "").strip()
    return "其他" if p in BAD_POS or len(p) < 3 else p

c = sqlite3.connect(DB)
c.row_factory = sqlite3.Row

rows = c.execute("SELECT id, word, pos, theme FROM words WHERE COALESCE(theme,'')<>''").fetchall()
child_cnt = Counter()
plan = []
for r in rows:
    parts = [x.strip() for x in (r["theme"] or "").split(",") if x.strip()]
    newparts = []
    for p in parts:
        if p in BIG:
            child = f"{p}·{norm_pos(r['pos'])}"
            newparts.append(child)
            child_cnt[child] += 1
        else:
            newparts.append(p)
    newparts = list(dict.fromkeys(newparts))
    if newparts != parts:
        plan.append((r["id"], r["word"], r["theme"], ",".join(newparts)))

print("将改动词数:", len(plan))
print("新子话题数:", len(child_cnt))
for child, n in sorted(child_cnt.items(), key=lambda x: -x[1]):
    print(f"  {n:>4}  {child}")
print("\n将删除父话题登记:", BIG)

if not COMMIT:
    print("\n(dry-run，未写库)")
    sys.exit(0)

# 1) 更新 words.theme
for wid, word, old, new in plan:
    c.execute("UPDATE words SET theme=? WHERE id=?", (new, wid))
# 2) 登记新子话题，删除父话题
for child in child_cnt:
    c.execute("INSERT OR IGNORE INTO themes(name, desc, builtin, sort) VALUES (?,?,1,0)", (child, ""))
c.execute("DELETE FROM themes WHERE name IN (%s)" % ",".join("?" * len(BIG)), BIG)
# 3) 同步 overrides：父段同样替换为子话题
ovs = c.execute("SELECT word_id, themes FROM theme_overrides WHERE COALESCE(themes,'')<>''").fetchall()
for ov in ovs:
    w = c.execute("SELECT pos FROM words WHERE id=?", (ov["word_id"],)).fetchone()
    pos = w["pos"] if w else ""
    oparts = [x.strip() for x in (ov["themes"] or "").split(",") if x.strip()]
    nparts = []
    for p in oparts:
        if p in BIG:
            nparts.append(f"{p}·{norm_pos(pos)}")
        else:
            nparts.append(p)
    nparts = list(dict.fromkeys(nparts))
    c.execute("UPDATE theme_overrides SET themes=?, updated_at=datetime('now','localtime') WHERE word_id=?",
              (",".join(nparts), ov["word_id"]))
c.commit()
print("\n已提交。")
