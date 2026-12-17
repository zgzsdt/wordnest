import sqlite3
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
print("== reading_synonyms 表结构 ==")
for r in c.execute("select sql from sqlite_master where name like 'reading_syn%'"):
    print(r[0])
print("\n== 行数 ==", c.execute("select count(*) from reading_synonyms").fetchone()[0])
print("\n== 前 5 行 ==")
for r in c.execute("select * from reading_synonyms limit 5"):
    print(dict(r))
print("\n== 有没有 afraid / fear 相关的组 ==")
cols = [d[1] for d in c.execute("PRAGMA table_info(reading_synonyms)")]
print("列：", cols)
c.close()