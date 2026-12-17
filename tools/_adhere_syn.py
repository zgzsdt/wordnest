import sqlite3

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

print("=== 表结构 ===")
print(c.execute("select sql from sqlite_master where name='reading_synonyms'").fetchone()[0])

print("\n=== 现有分类（含条数）===")
for r in c.execute("select cat, count(*) n, group_concat(tone) t from reading_synonyms group by cat order by n desc"):
    print(f"  {r['cat']:<10} {r['n']:>3} 条")

print("\n=== 与“坚持/持续”相关的现有条目 ===")
for r in c.execute("""select id,cat,term,zh,note,tone from reading_synonyms
   where cat like '%坚持%' or cat like '%持续%' or cat like '%忍耐%'
      or term in ('adhere','cling','hold','insist','persist','firm','last','maintain','preserve','soldier','stick')
   order by cat, term"""):
    print(f"  [{r['cat']}] {r['term']:<12} {r['zh']:<14} tone={r['tone']} | {r['note']}")

print("\n=== 这些词在 words 表里有没有 ===")
for w in ("adhere", "cling", "hold", "insist", "persist", "firm", "last", "maintain", "preserve", "soldier"):
    r = c.execute("select id, word, meaning from words where word=? collate nocase", (w,)).fetchone()
    print(f"  {w:<10}", f"id={r['id']} {r['meaning'][:28]}" if r else "【词库没有】")

print("\n=== 总条数 / 分类数 ===")
print(" ", c.execute("select count(*) from reading_synonyms").fetchone()[0], "条 /",
      c.execute("select count(distinct cat) from reading_synonyms").fetchone()[0], "组")
c.close()