# 把 against 词群图上「①相对、相反」那簇放进「阅读替换」
import shutil
import sqlite3

shutil.copy2("words.db", "words.db.before-opposite-syn.bak")

CAT = "相对、相反"
ROWS = [
    ("against",    "反对；相对、相反",   "against the law / as against",       "中"),
    ("opposite",   "相反的、对立的",     "the opposite of / opposite to",      "中"),
    ("contrary",   "相反的、对立的",     "on the contrary / contrary to",      "中"),
    ("conversely", "相反地（副词）",     "句首用逗号隔开：Conversely, …",      "中"),
    ("reverse",    "相反的；颠倒、反转", "the reverse is true / in reverse",   "中"),
    ("inverse",    "相反的；倒数",       "in inverse proportion to",           "中"),
    ("relatively", "相对地、比较地",     "relatively speaking / relatively few", "中"),
]

c = sqlite3.connect("words.db")
added = skipped = 0
for term, zh, note, tone in ROWS:
    if c.execute("select 1 from reading_synonyms where cat=? and term=? collate nocase",
                 (CAT, term)).fetchone():
        skipped += 1
        continue
    wid = c.execute("select id from words where word=? collate nocase", (term,)).fetchone()
    c.execute("insert into reading_synonyms(cat, term, zh, note, word_id, tone) values (?,?,?,?,?,?)",
              (CAT, term, zh, note, wid[0] if wid else None, tone))
    added += 1
c.commit()

print(f"新增 {added} 条，跳过 {skipped} 条\n")
for r in c.execute("select term, zh, note, tone, word_id from reading_synonyms where cat=? order by id",
                   (CAT,)):
    print(f"  {r[0]:<11} {r[1]:<24} {r[2]:<36} {r[3]}  word_id={r[4]}")
print("\n全库总条数：", c.execute("select count(*) from reading_synonyms").fetchone()[0])
c.close()