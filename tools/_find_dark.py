import sqlite3

c = sqlite3.connect("words.db")
print("dark 所在组：")
for r in c.execute(
    "select group_id, count(*) from similar_words where group_id in "
    "(select group_id from similar_words where word='dark') group by group_id"
):
    print("  组", r[0], "共", r[1], "词")

for w in ("dark", "dare", "dear", "read"):
    r = c.execute("select id, word from words where word=? collate nocase", (w,)).fetchone()
    print(f"  {w}: {r}")
c.close()