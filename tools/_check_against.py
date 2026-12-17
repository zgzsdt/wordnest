import sqlite3
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
print("== word_synonyms 结构 ==")
print(c.execute("select sql from sqlite_master where name='word_synonyms'").fetchone()[0])
print("\n== against 的义项 ==")
for r in c.execute("select * from word_senses where word_id=(select id from words where word='against')"):
    print(dict(r))
print("\n== against 的近义记录 ==")
for r in c.execute("select * from word_synonyms where word_id=(select id from words where word='against')"):
    print(dict(r))
c.close()