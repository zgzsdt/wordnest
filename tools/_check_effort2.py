import sqlite3
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
print("== effort 的义项 ==")
for r in c.execute("select * from word_senses where word_id=526"):
    print({k: r[k] for k in r.keys()})
print("\n== effort 的近义 / 形近 ==")
for r in c.execute("select 'syn' as t, word from word_synonyms where word_id=526 union all "
                   "select 'sim', word from similar_words where word_id=526"):
    print("  ", r[0], r[1])
c.close()