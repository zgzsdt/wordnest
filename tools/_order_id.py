import sqlite3

c = sqlite3.connect("words.db")
rows = c.execute(
    "select id, word from words where word in ('hat','have','havoc','hawk','hazel') order by word"
).fetchall()
for i, w in rows:
    print(f"{i:>5}  {w}")
print("\n各自在本表中的位置（按字母序第几个）：")
for i, w in rows:
    pos = c.execute(
        "select count(*) from words where word collate nocase <= ?", (w,)
    ).fetchone()[0]
    print(f"{w:<8} id={i:<6} 字母序第 {pos} 个")
c.close()