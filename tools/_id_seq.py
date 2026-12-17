import sqlite3

c = sqlite3.connect("words.db")
q = lambda s: c.execute(s).fetchone()[0]
print("count   ", q("select count(*) from words"))
print("min id  ", q("select min(id) from words"))
print("max id  ", q("select max(id) from words"))
print("seq     ", q("select seq from sqlite_sequence where name='words'"))
print("空洞数  ", q("select max(id)-min(id)+1-count(*) from words"))
print("前 20 个空位", [i for i in range(1, 60) if not c.execute("select 1 from words where id=?", (i,)).fetchone()])