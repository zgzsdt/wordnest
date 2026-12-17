import sqlite3

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

print("== 全库形近统计 ==")
for q, label in [
    ("select count(*) from similar_groups", "组数"),
    ("select count(*) from similar_words", "词条数"),
    ("select count(*) from similar_groups where reason='镜像词 · 倒读成词'", "镜像组"),
]:
    print(f"  {label}: {c.execute(q).fetchone()[0]}")

print("\n== 真镜像候选词是否在库里 ==")
for w in ("raw", "was", "liar", "tops", "pots", "trop", "sport", "epat"):
    r = c.execute("select id, word from words where word=? collate nocase", (w,)).fetchone()
    print(f"  {w:<8} {'id=' + str(r['id']) if r else '词库没有'}")

print("\n== 各组第一个词（决定它在形近页排哪一段）==")
for r in c.execute(
        "select g.id, (select word from similar_words where group_id=g.id order by ord limit 1) head "
        "from similar_groups g where g.reason='镜像词 · 倒读成词' order by lower(head)"):
    print(f"  {r['head']:<8} #{r['id']}")
c.close()