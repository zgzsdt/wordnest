import sqlite3

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

pairs = [
    ("are", "era"), ("dog", "god"), ("net", "ten"), ("pan", "nap"),
    ("pat", "tap", "tape"), ("saw", "war"), ("bats", "stab"), ("deer", "reed"),
    ("doom", "mood"), ("edit", "tide"), ("evil", "live"), ("flow", "wolf"),
    ("loop", "pool"), ("part", "trap"), ("pets", "step"), ("lie", "rail"),
    ("spot", "sport", "stop"), ("drawer", "reward"),
]
allw = []
for p in pairs:
    for w in p:
        if w not in allw:
            allw.append(w)

print(f"共 {len(allw)} 个词\n")
missing = []
for w in allw:
    r = c.execute("select id, word, meaning, theme, level from words where word=? collate nocase", (w,)).fetchone()
    if r:
        th = r["theme"] or "（无）"
        print(f"  {w:<8} id={r['id']:<5} theme={th:<28} {r['meaning'][:22]}")
    else:
        missing.append(w)
        print(f"  {w:<8} 【词库没有】")
print("\n缺失:", missing)

print("\n现有话题（按词数）:")
for r in c.execute("select theme, count(*) n from words where coalesce(theme,'')<>'' group by theme order by n desc"):
    print(f"  {r['theme']:<24} {r['n']}")
c.close()