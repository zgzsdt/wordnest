import os
import shutil
import sqlite3
import tempfile

src = "words.db"
tmp = os.path.join(tempfile.gettempdir(), "wnidtest")
os.makedirs(tmp, exist_ok=True)
dst = os.path.join(tmp, "words.db")
for suf in ("", "-wal", "-shm"):
    if os.path.exists(dst + suf):
        os.remove(dst + suf)
shutil.copy(src, dst)

c = sqlite3.connect(dst)
c.row_factory = sqlite3.Row
print(c.execute("select sql from sqlite_master where name='words'").fetchone()[0])
print("\n--- 插入前 ---")
print("max id", c.execute("select max(id) from words").fetchone()[0])
print("seq   ", c.execute("select seq from sqlite_sequence where name='words'").fetchone()[0])
print("22 号  ", c.execute("select count(*) from words where id=22").fetchone()[0])
print("have  ", c.execute("select id from words where word='have'").fetchone()[0])
print("hat   ", c.execute("select id from words where word='hat'").fetchone())
print("haven ", c.execute("select id from words where word='haven'").fetchone())

# 按字母位置插在 have 和 haze 之间
cur = c.execute(
    "INSERT INTO words(word, phonetic, pos, meaning, level) VALUES(?,?,?,?,?)",
    ("havoc", "/ˈhævək/", "n.", "大破坏；浩劫", ""),
)
c.commit()
print("\n--- 普通插入 havoc 后 ---")
print("新 id ", cur.lastrowid)
print("seq   ", c.execute("select seq from sqlite_sequence where name='words'").fetchone()[0])
print("22 号  ", c.execute("select count(*) from words where id=22").fetchone()[0])

# 显式指定 id 填空位
try:
    c.execute(
        "INSERT INTO words(id, word, phonetic, pos, meaning, level) VALUES(?,?,?,?,?,?)",
        (22, "havoc2", "/x/", "n.", "测试填空", ""),
    )
    c.commit()
    print("\n--- 显式 id=22 插入 ---")
    print("成功，22 号现在 =", c.execute("select word from words where id=22").fetchone()[0])
    print("seq 仍是", c.execute("select seq from sqlite_sequence where name='words'").fetchone()[0])
except Exception as e:
    print("\n显式 id=22 失败:", e)

c.close()