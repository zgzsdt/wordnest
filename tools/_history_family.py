import sqlite3
c = sqlite3.connect("words.db")
candidates = ["legacy", "ancestor", "archaeology", "archeology", "excavation", "ruin", "ruins",
              "relic", "ancestral", "heritage", "civilization", "civilization", "medieval",
              "monument", "museum", "festival", "tradition", "custom", "origin", "originate",
              "ancient", "primitive", "feudal", "dynasty", "imperial", "empire", "colony",
              "colonial", "revolution", "warrior", "tribe", "ancient", "memorial", "commemorate",
              "anniversary", "memento", "excavate", "barbaric", "barbarian", "haiku", "relics",
              "civilise", "civilise", "civilisation", "renaissance", "taboo", "antique", "historic",
              "historical", "custom", "convention", "culture", "thanksgiving", "archaeologist",
              "prehistoric", "antiquity", "folklore", "mythology", "legend", "epic", "anecdote"]
for w in candidates:
    r = c.execute("select id, word, meaning, theme, pos from words where word=? collate nocase", (w,)).fetchone()
    if r:
        print(f"  {r[1]:<16} theme={str(r[3]):<26} pos={r[4] or '':<18} {r[2]}")
    else:
        print(f"  {w:<16} 【词库没有】")
c.close()