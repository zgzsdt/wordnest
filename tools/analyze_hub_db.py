# -*- coding: utf-8 -*-
"""分析 haidii_hub.db 表结构与词书数据"""
import sqlite3, json

c = sqlite3.connect(r"C:\Users\27916\Desktop\求职\第一个项目——英语单词\_lw_extracted\haidii_hub.db")
tables = [t[0] for t in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print("表:", tables)
for t in tables:
    n = c.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
    print("  %s: %d 行" % (t, n))

# 看每个表的列
for t in tables:
    cols = [x[1] for x in c.execute('PRAGMA table_info("%s")' % t).fetchall()]
    print(t, "列:", cols)
    if n := c.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]:
        rows = c.execute('SELECT * FROM "%s" LIMIT 2' % t).fetchall()
        for r in rows:
            s = str(r)[:300]
            print("   样例:", s)
