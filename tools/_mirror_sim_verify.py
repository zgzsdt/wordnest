import sqlite3

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

PAIRS = [
    ("are", "era"), ("dog", "god"), ("net", "ten"), ("pan", "nap"),
    ("pat", "tap", "tape"), ("saw", "war"), ("bats", "stab"), ("deer", "reed"),
    ("doom", "mood"), ("edit", "tide"), ("evil", "live"), ("flow", "wolf"),
    ("loop", "pool"), ("part", "trap"), ("pets", "step"), ("lie", "rail"),
    ("spot", "sport", "stop"), ("drawer", "reward"),
]

ok = True
print("== 1. 每组人数、成员 ==")
groups = {}
for g in c.execute("select id from similar_groups where reason='镜像词 · 倒读成词' order by id"):
    ws = [r["word"] for r in c.execute(
        "select word from similar_words where group_id=? order by ord", (g["id"],))]
    groups[g["id"]] = ws
    print(f"  #{g['id']} {len(ws)} 人: {' / '.join(ws)}")
if len(groups) != 18:
    ok = False
    print(f"  !! 组数 {len(groups)}，应为 18")

print("\n== 2. 组内倒读/变位情况（只做提示，用户自定的关系不强制）==")
for gid, ws in groups.items():
    if len(ws) != 2:
        continue
    a, b = ws
    if a[::-1].lower() == b.lower():
        continue
    if sorted(a.lower()) == sorted(b.lower()):
        print(f"  · #{gid} {a}/{b} 是变位词（字母相同、顺序不同），不是严格倒读")
    else:
        print(f"  · #{gid} {a}/{b} 既不是倒读也不是变位，按用户给定的关联建组")

print("\n== 3. 双向可见（模拟 /api/word 的 similar 查询）==")
for gid, ws in groups.items():
    for w in ws:
        rows = [r["word"] for r in c.execute(
            "select sw.word from similar_words sw where sw.group_id in "
            "(select group_id from similar_words where word=? collate nocase and group_id is not null) "
            "and lower(sw.word)<>lower(?)", (w, w))]
        for m in ws:
            if m.lower() != w.lower() and m.lower() not in [x.lower() for x in rows]:
                ok = False
                print(f"  !! {w} 看不到 {m}")

print("\n== 4. 是否有重复组 ==")
sig = {}
for gid, ws in groups.items():
    k = tuple(sorted(x.lower() for x in ws))
    if k in sig:
        ok = False
        print(f"  !! #{sig[k]} 与 #{gid} 重复：{ws}")
    sig[k] = gid

print("\n== 5. 抽三个词看完整形近列表 ==")
for w in ("dog", "spot", "drawer"):
    rows = c.execute(
        "select sw.word, sg.reason from similar_words sw "
        "left join similar_groups sg on sg.id=sw.group_id "
        "where sw.group_id in (select group_id from similar_words where word=? collate nocase) "
        "and lower(sw.word)<>lower(?) order by sw.group_id", (w, w)).fetchall()
    print(f"  {w}: " + ", ".join(f"{r['word']}‹{r['reason'] or ''}›" for r in rows))

print("\n结论：", "全部通过" if ok else "有问题，见 !!")
c.close()