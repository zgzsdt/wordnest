import sqlite3
c = sqlite3.connect("words.db")
print("仍空且 word_id 有值:", c.execute(
    "select count(*) from similar_words where coalesce(trim(meaning),'')='' and word_id is not null").fetchone()[0])
print("仍空总条数:", c.execute(
    "select count(*) from similar_words where coalesce(trim(meaning),'')=''").fetchone()[0])
for r in c.execute("select group_id, word, word_id from similar_words "
                   "where coalesce(trim(meaning),'')=''"):
    print("  ", r)
print("\n抽查：")
for r in c.execute("select sw.word, sw.meaning from similar_words sw "
                   "where sw.word in ('ancient','marine','coherent','adhere','sphere') limit 8"):
    print("  ", r)
c.close()