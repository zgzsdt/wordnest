# -*- coding: utf-8 -*-
import sqlite3
c = sqlite3.connect("words.db")
for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
    print(r[0])
