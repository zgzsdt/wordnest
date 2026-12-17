import sqlite3
c = sqlite3.connect("words.db")
print("== 所有 cat ==")
for i, r in enumerate(c.execute("select cat, count(*) from reading_synonyms group by cat order by cat")):
    print(f"  {i+1:>2}. {r[0]}  ({r[1]})")
print("\n== 含 fear / afraid / 怕 / 恐 的记录 ==")
for r in c.execute("select cat, term, zh, note, word_id, tone from reading_synonyms "
                   "where cat like '%怕%' or cat like '%恐%' or term in "
                   "('afraid','fear','fright','terror','dread','scared','terrify','frighten','daunting')"):
    print("  ", r)
c.close()