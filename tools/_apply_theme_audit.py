# -*- coding: utf-8 -*-
"""按复核结论调整话题归类。
moves: 现话题替换为目标话题（A 档）。
adds : 保留现话题，追加目标话题（B 档 + C 植物/动物食材）。
默认 dry-run 只打印对照；COMMIT=1 才写库并同步 theme_overrides。
"""
import os, sqlite3, sys

DB = "words.db"
COMMIT = os.environ.get("COMMIT") == "1"

# A 档：挪出（替换）
MOVES = {
    1129: "天气与气候",      # ice
    2056: "植物与植被",      # wood
    3378: "植物与植被",      # log
    3409: "植物与植被",      # wooden
    2723: "植物与植被",      # cotton
    5352: "动物与昆虫",      # wool
    3036: "天文与宇宙",      # alien
    4748: "医学与健康",      # coronavirus
}
# B 档：补挂
ADDS = {
    3772: "天文与宇宙",      # spacecraft
    1637: "政治与外交",      # officer
    1603: "政治与外交",      # administration
    431:  "政治与外交",      # law
    969:  "政治与外交",      # legal
    2138: "历史与文化",      # historian
}
# C 植物性食材/作物：补植物
PLANTS = [2408, 2928, 3471, 4965, 5310, 2098, 4551, 5171, 5698]
# C 动物性食材：补动物
ANIMALS = [1951, 3077, 4792, 4986]
for wid in PLANTS:
    ADDS[wid] = "植物与植被"
for wid in ANIMALS:
    ADDS[wid] = "动物与昆虫"

c = sqlite3.connect(DB)
c.row_factory = sqlite3.Row

def split(t):
    return [p.strip() for p in (t or "").split(",") if p.strip()]

changes = []
for wid, target in MOVES.items():
    r = c.execute("SELECT word, theme FROM words WHERE id=?", (wid,)).fetchone()
    old = split(r["theme"])
    new = [target]
    changes.append((wid, r["word"], old, new, "挪出"))
for wid, target in ADDS.items():
    r = c.execute("SELECT word, theme FROM words WHERE id=?", (wid,)).fetchone()
    old = split(r["theme"])
    new = old[:]
    if target not in new:
        new.append(target)
    changes.append((wid, r["word"], old, new, "补挂"))

for wid, word, old, new, kind in changes:
    print(f"[{kind}] #{wid} {word}: {','.join(old)}  ->  {','.join(new)}")

if not COMMIT:
    print("\n(dry-run，未写库；设 COMMIT=1 执行)")
    sys.exit(0)

for wid, word, old, new, kind in changes:
    c.execute("UPDATE words SET theme=? WHERE id=?", (",".join(new), wid))
    # 同步 override：仅当已有记录才更新，避免新造覆盖记录
    ov = c.execute("SELECT word_id FROM theme_overrides WHERE word_id=?", (wid,)).fetchone()
    if ov:
        c.execute("UPDATE theme_overrides SET themes=?, updated_at=datetime('now','localtime') WHERE word_id=?",
                  (",".join(new), wid))
c.commit()
print("\n已提交，共改动", len(changes), "条。")
