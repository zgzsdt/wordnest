import sqlite3
c = sqlite3.connect("words.db")
print("== 所有表 ==")
for r in c.execute("select name from sqlite_master where type='table' order by name"):
    print("  ", r[0])
print("\n== 是否有 themes 表 ==")
r = c.execute("select sql from sqlite_master where name='themes'").fetchone()
print(r[0] if r else "无")
c.close()