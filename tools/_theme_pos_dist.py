import sqlite3
c = sqlite3.connect("words.db")
for t in ["社会与发展", "人文与社会思想"]:
    print(f"\n===== {t} 二级类（pos）分布 =====")
    rows = c.execute("select pos, count(*) n from words where theme=? group by pos order by n desc", (t,)).fetchall()
    for p, n in rows:
        print(f"  {n:>4}  {p}")
c.close()