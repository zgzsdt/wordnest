import os
import shutil
import sqlite3

PAIRS = [
    ("are", "era"), ("dog", "god"), ("net", "ten"), ("pan", "nap"),
    ("pat", "tap", "tape"), ("saw", "war"), ("bats", "stab"), ("deer", "reed"),
    ("doom", "mood"), ("edit", "tide"), ("evil", "live"), ("flow", "wolf"),
    ("loop", "pool"), ("part", "trap"), ("pets", "step"), ("lie", "rail"),
    ("spot", "sport", "stop"), ("drawer", "reward"),
]
REASON = "镜像词 · 倒读成词"

# 备份只做一次：脚本会重跑（幂等检查），重跑时再复制就把"改动前"的样本覆盖成改动后的了
if not os.path.exists("words.db.before-mirrorsim.bak"):
    shutil.copy("words.db", "words.db.before-mirrorsim.bak")
    print("备份 → words.db.before-mirrorsim.bak\n")

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

made = 0
for pair in PAIRS:
    # 已经有一模一样的组就跳过，重复跑脚本不会翻倍
    exist = None
    for g in c.execute("select id from similar_groups where reason=?", (REASON,)):
        names = {r["word"].lower() for r in c.execute(
            "select word from similar_words where group_id=?", (g["id"],))}
        if names == {w.lower() for w in pair}:
            exist = g["id"]
            break
    if exist:
        print(f"  已存在 {'/'.join(pair)} → 跳过（组 #{exist}）")
        continue

    gid = c.execute("insert into similar_groups(reason) values(?)", (REASON,)).lastrowid
    for i, w in enumerate(pair):
        r = c.execute("select id, phonetic, pos, meaning from words where word=? collate nocase",
                      (w,)).fetchone()
        if r:
            c.execute(
                "insert into similar_words(group_id, word_id, word, phonetic, pos, meaning, ord) "
                "values(?,?,?,?,?,?,?)",
                (gid, r["id"], w, r["phonetic"] or "", r["pos"] or "", r["meaning"] or "", i))
        else:
            # 词库没有的词（are / bats / pets）用字符串快照挂在组里，
            # 图上能看见、能构成镜像对，点开没有详情——跟 ought 同样的处理
            c.execute(
                "insert into similar_words(group_id, word_id, word, phonetic, pos, meaning, ord) "
                "values(?,NULL,?,'','','',?)", (gid, w, i))
    made += 1
    print(f"  新建 {'/'.join(pair)} → 组 #{gid}")

c.commit()
print(f"\n新建 {made} 组")

print("\n=== 核对：每组人数与成员 ===")
for r in c.execute("select id from similar_groups where reason=? order by id", (REASON,)):
    ws = [x["word"] for x in c.execute(
        "select word from similar_words where group_id=? order by ord", (r["id"],))]
    print(f"  #{r['id']:<5} {' / '.join(ws)}")
c.close()