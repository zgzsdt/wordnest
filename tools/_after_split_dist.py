import sqlite3
c = sqlite3.connect("words.db")
for t in ["历史与文化", "人文与社会思想", "社会与发展"]:
    print(f"\n===== {t} 二级类分布 =====")
    for p, n in c.execute("SELECT pos, COUNT(*) n FROM words WHERE ','||theme||',' LIKE ? GROUP BY pos ORDER BY n DESC",
                          (f"%,{t},%",)):
        print(f"  {n:>4}  {p}")
c.close()