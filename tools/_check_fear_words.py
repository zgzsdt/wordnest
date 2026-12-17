import sqlite3
c = sqlite3.connect("words.db")
print("== tone 取值分布 ==")
for r in c.execute("select tone, count(*) from reading_synonyms group by tone"):
    print("  ", r)
print("\n== 这 9 个词的库内信息 ==")
for w in ["afraid", "daunting", "dread", "fear", "fright", "frighten",
          "scared", "terrify", "terror"]:
    r = c.execute("select id, word, phonetic, meaning from words where word=? collate nocase",
                  (w,)).fetchone()
    print(f"  {w:<10} {r}")
c.close()