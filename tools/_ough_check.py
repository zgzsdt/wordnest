import sqlite3

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

g1 = ["ought", "rough", "thought", "though", "although", "through", "thorough", "throughout"]
g2 = ["cough", "drought", "tough", "plough", "enough", "ought", "rough"]
allw = sorted(set(g1 + g2))

ids = {}
for w in allw:
    r = c.execute("select id, word, meaning from words where word=? collate nocase", (w,)).fetchone()
    ids[w] = r["id"] if r else None

print("=== 现有形近组归属 ===")
for w in allw:
    wid = ids[w]
    if not wid:
        print(f"  {w:<12} 【词库无此词】")
        continue
    rows = c.execute(
        """select g.id gid, g.reason,
                  (select group_concat(word,' / ') from similar_words x where x.group_id=g.id) ws
           from similar_words sw join similar_groups g on g.id=sw.group_id
           where sw.word_id=?""", (wid,)
    ).fetchall()
    if rows:
        for r in rows:
            print(f"  {w:<12} → 组#{r['gid']}: {r['ws']}")
    else:
        print(f"  {w:<12} → 不在任何组")

print("\n=== 已含 2 个以上 ough 词的组 ===")
for r in c.execute(
    """select g.id, g.reason,
              (select group_concat(word,' / ') from similar_words x where x.group_id=g.id) ws
       from similar_groups g
       where (select sum(case when x.word like '%ough%' then 1 else 0 end)
              from similar_words x where x.group_id=g.id) >= 2"""
):
    print(f"  组#{r['id']} [{r['reason']}] {r['ws']}")

print("\n=== 黑名单里有没有这些词 ===")
for w in allw:
    r = c.execute("select word from similar_hidden where word=? collate nocase", (w,)).fetchone()
    if r:
        print(f"  {w} 在黑名单里")

print("\n=== 拼写邻居配置 ===")
import json
d = json.load(open("data/spelling_neighbors.json", encoding="utf-8"))
for w in allw:
    if w in d:
        print(f"  {w}: {d[w]}")
c.close()