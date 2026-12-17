import sqlite3
c = sqlite3.connect("words.db")
for x in c.execute("select id,cat,term,zh,tone,word_id from reading_synonyms where term='issue'"):
    print(x)
print("僻义计数:", c.execute("select count(*) from reading_synonyms where tone='僻'").fetchone()[0])
c.close()
