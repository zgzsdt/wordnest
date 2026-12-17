# 把「害怕」这一簇（afraid 词群图上那 8 个 + 中心词本身）放进「阅读替换」
import shutil
import sqlite3

shutil.copy2("words.db", "words.db.before-fear-syn.bak")

CAT = "害怕"
ROWS = [
    ("afraid",   "害怕的、担心的",            "be afraid of / be afraid to do；I'm afraid 恐怕", "中"),
    ("fear",     "恐惧；害怕",                "for fear of / fear that",                        "中"),
    ("fright",   "惊吓、惊恐",                "give sb a fright / in fright",                   "中"),
    ("frighten", "使害怕、吓唬",              "frighten sb away / frighten sb into doing",      "贬"),
    ("scared",   "害怕的、受惊的",            "be scared of / scared to death（口语）",         "中"),
    ("terrify",  "使恐惧、吓坏",              "be terrified of / at",                           "贬"),
    ("terror",   "恐怖、恐惧",                "in terror / a reign of terror",                  "贬"),
    ("dread",    "畏惧、害怕（做某事）",      "dread doing sth / dread to think",               "中"),
    ("daunting", "令人畏惧的、望而生畏的",    "a daunting task 艰巨的任务",                     "贬"),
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

print(f"新增 {added} 条，跳过已存在 {skipped} 条\n")
for r in c.execute("select term, zh, note, tone, word_id from reading_synonyms "
                   "where cat=? order by id", (CAT,)):
    print(f"  {r[0]:<10} {r[1]:<22} {r[2]:<40} {r[3]}  word_id={r[4]}")
print("\n全库总条数：", c.execute("select count(*) from reading_synonyms").fetchone()[0])
c.close()