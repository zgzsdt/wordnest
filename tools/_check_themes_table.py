import sqlite3
c = sqlite3.connect("words.db")
print("== themes 表 ==")
for r in c.execute("select id, name, builtin, desc from themes order by id"):
    print("  ", r)
print("\n总数:", c.execute("select count(*) from themes").fetchone()[0])
c.close()