import shutil
import sqlite3

shutil.copy("words.db", "words.db.before-mirror.bak")
print("备份 → words.db.before-mirror.bak\n")

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

groups = {
    "镜像词": ["era", "ten", "pat", "tap", "saw", "war", "dog", "god", "net", "pan",
              "nap", "lie", "tape", "stab", "deer", "reed", "doom", "mood", "edit",
              "tide", "evil", "live", "flow", "wolf", "loop", "pool", "part", "trap",
              "step", "rail", "spot", "stop", "sport", "drawer", "reward"],
    "镜像词·三字母": ["era", "ten", "pat", "tap", "saw", "war", "dog", "god", "net",
                     "pan", "nap", "lie"],
    "镜像词·四字母以上": ["tape", "stab", "deer", "reed", "doom", "mood", "edit", "tide",
                        "evil", "live", "flow", "wolf", "loop", "pool", "part", "trap",
                        "step", "rail", "spot", "stop", "sport", "drawer", "reward"],
}

sub_of = {}
for w in groups["镜像词·三字母"]:
    sub_of[w] = "镜像词·三字母"
for w in groups["镜像词·四字母以上"]:
    sub_of[w] = "镜像词·四字母以上"

changed = 0
for w, sub in sub_of.items():
    r = c.execute("select id, theme from words where word=? collate nocase", (w,)).fetchone()
    if not r:
        print(f"  跳过 {w}（词库没有）")
        continue
    parts = [p for p in (r["theme"] or "").split(",") if p]
    before = list(parts)
    for t in ("镜像词", sub):
        if t not in parts:
            parts.append(t)
    if parts != before:
        c.execute("update words set theme=? where id=?", (",".join(parts), r["id"]))
        changed += 1
    # 同步 override，防止 build_themes.py 重跑覆盖
    c.execute(
        "insert into theme_overrides(word_id, themes, updated_at) values(?,?,datetime('now','localtime')) "
        "on conflict(word_id) do update set themes=excluded.themes, updated_at=excluded.updated_at",
        (r["id"], ",".join(parts)))
c.commit()
print(f"更新 {changed} 个词的 theme，并写入 theme_overrides\n")

print("=== 话题词数核对 ===")
for name in groups:
    rows = c.execute(
        "select word from words where ','||theme||',' like ? order by word collate nocase",
        ("%," + name + ",%",)).fetchall()
    print(f"  {name:<16} {len(rows)} 词：{' / '.join(x['word'] for x in rows)}")

print("\n=== 原话题是否保留 ===")
for w in ("dog", "deer", "wolf", "war", "war"):
    r = c.execute("select word, theme from words where word=?", (w,)).fetchone()
    print(f"  {r['word']:<8} {r['theme']}")
c.close()