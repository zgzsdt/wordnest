import sqlite3

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
print("=== 组#3713 成员与 ord ===")
for r in c.execute("select id, word, word_id, ord from similar_words where group_id=3713 order by ord"):
    print(f"  id={r['id']:<5} ord={r['ord']:<3} {r['word']:<12} word_id={r['word_id']}")
print("  reason:", c.execute("select reason from similar_groups where id=3713").fetchone()[0])

print("\n=== 组#3832 / #3931 ===")
for gid in (3832, 3931):
    print(f"  组#{gid} reason=", c.execute("select reason from similar_groups where id=?", (gid,)).fetchone()[0])
    for r in c.execute("select word, ord from similar_words where group_id=? order by ord", (gid,)):
        print("    ", r["ord"], r["word"])

print("\n=== similar_hidden 全部内容 ===")
for r in c.execute("select word_id, word from similar_hidden"):
    print(f"  {r['word_id']} → {r['word']}")

print("\n=== 各组最大 id ===")
print("  similar_groups max:", c.execute("select max(id) from similar_groups").fetchone()[0])
print("  similar_words max:", c.execute("select max(id) from similar_words").fetchone()[0])
c.close()