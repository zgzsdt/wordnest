import sqlite3

c = sqlite3.connect("words.db")
for r in c.execute("select name, sql from sqlite_master where name in "
                   "('similar_groups','similar_words','similar_hidden')"):
    print(r[0], "->")
    print(r[1])
    print()
c.close()