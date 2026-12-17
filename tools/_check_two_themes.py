import sqlite3
c = sqlite3.connect("words.db")

for t in ["社会与发展", "人文与社会思想"]:
    n = c.execute("select count(*) from words where theme=?", (t,)).fetchone()[0]
    print(f"\n== {t}  {n} 词 ==")
    rows = c.execute("select word, meaning from words where theme=? order by word collate nocase", (t,)).fetchall()
    for w, m in rows[:25]:
        print(f"  {w:<18} {m}")
    if len(rows) > 25:
        print(f"  …… 其余 {len(rows)-25} 个")

print("\n== 两个话题的交集 ==")
a = {r[0] for r in c.execute("select word from words where theme='社会与发展'")}
b = {r[0] for r in c.execute("select word from words where theme='人文与社会思想'")}
print(f"  交集 {len(a & b)}：", sorted(a & b))
print(f"  只在「社会与发展」: {len(a-b)}")
print(f"  只在「人文与社会思想」: {len(b-a)}")

print("\n== 全部话题及词数 ==")
for r in c.execute("select theme, count(*) n from words where theme<>'' group by theme order by n desc"):
    print(f"  {r[1]:>5}  {r[0]}")
c.close()