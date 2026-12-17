import sqlite3

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

pairs = [
    ("era",), ("dog", "god"), ("net", "ten"), ("pan", "nap"),
    ("pat", "tap", "tape"), ("saw", "war"), ("stab",), ("deer", "reed"),
    ("doom", "mood"), ("edit", "tide"), ("evil", "live"), ("flow", "wolf"),
    ("loop", "pool"), ("part", "trap"), ("step",), ("lie", "rail"),
    ("spot", "sport", "stop"), ("drawer", "reward"),
]
words = []
for p in pairs:
    for w in p:
        if w not in words:
            words.append(w)

print("词 | 已有形近组数 | 已在隐藏名单 | 组内已含的同伴")
for w in words:
    r = c.execute("select id from words where word=? collate nocase", (w,)).fetchone()
    if not r:
        print(f"  {w:<8} 词库没有")
        continue
    gids = [x[0] for x in c.execute(
        "select distinct group_id from similar_words where word_id=? or word=? collate nocase", (r["id"], w))]
    hidden = [x[0] for x in c.execute("select word from similar_hidden where word_id=?", (r["id"],))]
    mates = []
    for g in gids:
        for x in c.execute("select word from similar_words where group_id=? and lower(word)<>lower(?)", (g, w)):
            mates.append(x[0])
    pair = [p for p in pairs if w in p][0]
    already = [m for m in mates if m.lower() in [q.lower() for q in pair] and m.lower() != w.lower()]
    print(f"  {w:<8} 组数={len(gids):<2} 隐藏={hidden if hidden else '-'} 同对已连={already if already else '-'}")
c.close()