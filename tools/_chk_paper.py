import sqlite3
c = sqlite3.connect("words.db")
for r in c.execute("select word, meaning, theme from words where word in "
                   "('newspaper','newspapers','magazine','journal','journalist') collate nocase"):
    print(r)
c.close()