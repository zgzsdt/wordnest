import sqlite3
c = sqlite3.connect("words.db")
for r in c.execute("select coalesce(tone,''), count(*) from reading_synonyms group by tone order by 2 desc"):
    print(r)
print("总条数:", c.execute("select count(*) from reading_synonyms").fetchone()[0])
print("组数:", c.execute("select count(distinct cat) from reading_synonyms").fetchone()[0])
c.close()
