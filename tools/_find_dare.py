import sqlite3

c = sqlite3.connect("words.db")
print("dare 所在组：")
for gid, n in c.execute(
    "select group_id, count(*) from similar_words where group_id in "
    "(select group_id from similar_words where word='dare') group by group_id"
):
    ws = [r[0] for r in c.execute(
        "select word from similar_words where group_id=? order by ord", (gid,))]
    print(f"  组 {gid} 共 {n} 词：{' / '.join(ws)}")

print("\n含 door 且含 dark 的组：")
for gid, in c.execute(
    "select group_id from similar_words where word='door'"
):
    ws = [r[0] for r in c.execute(
        "select word from similar_words where group_id=? order by ord", (gid,))]
    print(f"  组 {gid}：{' / '.join(ws)}")
c.close()