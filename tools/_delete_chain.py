"""删一个词，逐表核对留没留垃圾（副本库）。

挑一个「在形近组里 + 有近义 + 被别人当近义引用」的词，先给它补一条单词本记录
和两条学习记录，再调 DELETE，然后一张表一张表看。
"""
import os, sys, shutil, sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
TMP = os.path.join(os.environ.get("TEMP", "/tmp"), "wnbatch")
os.makedirs(TMP, exist_ok=True)
COPY = os.path.join(TMP, "words_delchain.db")
shutil.copyfile(os.path.join(ROOT, "words.db"), COPY)
os.environ["WORDS_DB"] = COPY

import app as A

con = sqlite3.connect(COPY)
con.row_factory = sqlite3.Row
uid = con.execute("SELECT id FROM users ORDER BY id LIMIT 1").fetchone()[0]
# 选：在形近组里（成员≥2）、有近义、还被别人当近义引用的词
row = con.execute("""
  SELECT w.id, w.word FROM words w
  WHERE EXISTS (SELECT 1 FROM similar_words s WHERE s.word_id=w.id)
    AND EXISTS (SELECT 1 FROM word_synonyms y WHERE y.word_id=w.id)
    AND EXISTS (SELECT 1 FROM word_synonyms z WHERE lower(z.syn_word)=lower(w.word) AND z.word_id<>w.id)
  ORDER BY w.freq DESC LIMIT 1""").fetchone()
wid, word = row["id"], row["word"]
print("测试词：%s #%d" % (word, wid))

# 先人为制造一些「属于它的数据」
con.execute("INSERT OR IGNORE INTO user_words(user_id, word_id, status) VALUES (?,?, 'learning')", (uid, wid))
con.execute("INSERT INTO study_logs(user_id, word_id, result, day) VALUES (?,?, 'known', '2026-12-10')", (uid, wid))
con.execute("INSERT INTO study_logs(user_id, word_id, result, day) VALUES (?,?, 'fuzzy', '2026-12-10')", (uid, wid))
con.commit()

mates = [r["word"] for r in con.execute(
    "SELECT DISTINCT sw.word FROM similar_words sw WHERE sw.group_id IN "
    "(SELECT group_id FROM similar_words WHERE word_id=?) AND lower(sw.word)<>lower(?)", (wid, word))]
print("同组形近：", mates)
refs = [r["word"] for r in con.execute(
    "SELECT w2.word FROM word_synonyms z JOIN words w2 ON w2.id=z.word_id "
    "WHERE lower(z.syn_word)=lower(?) AND z.word_id<>? LIMIT 5", (word, wid))]
print("把它当近义的词：", refs)
con.close()

cli = A.app.test_client()
with cli.session_transaction() as ss:
    ss["user_id"] = uid
r = cli.delete("/api/word/%d" % wid)
print("DELETE →", r.status_code, r.get_json())

con = sqlite3.connect(COPY)
con.row_factory = sqlite3.Row
print("\n== 逐表残留 ==")
checks = [
    ("words", "SELECT COUNT(*) FROM words WHERE id=?", (wid,)),
    ("word_senses", "SELECT COUNT(*) FROM word_senses WHERE word_id=?", (wid,)),
    ("word_synonyms(本词)", "SELECT COUNT(*) FROM word_synonyms WHERE word_id=?", (wid,)),
    ("word_synonyms(别人引用)", "SELECT COUNT(*) FROM word_synonyms WHERE lower(trim(syn_word))=lower(?)", (word,)),
    ("word_collocations", "SELECT COUNT(*) FROM word_collocations WHERE word_id=?", (wid,)),
    ("word_affixes", "SELECT COUNT(*) FROM word_affixes WHERE word_id=?", (wid,)),
    ("word_defs", "SELECT COUNT(*) FROM word_defs WHERE lower(trim(word))=lower(?)", (word,)),
    ("similar_words(本词行)", "SELECT COUNT(*) FROM similar_words WHERE word_id=? OR lower(trim(word))=lower(?)", (wid, word)),
    ("similar_hidden", "SELECT COUNT(*) FROM similar_hidden WHERE word_id=?", (wid,)),
    ("user_words", "SELECT COUNT(*) FROM user_words WHERE word_id=?", (wid,)),
    ("study_logs", "SELECT COUNT(*) FROM study_logs WHERE word_id=?", (wid,)),
    ("quiz_records", "SELECT COUNT(*) FROM quiz_records WHERE word_id=?", (wid,)),
]
for name, sql, args in checks:
    print("  %-26s %d" % (name, con.execute(sql, args).fetchone()[0]))

print("\n== 同组邻居还显示它吗 ==")
for m in mates[:4]:
    j = cli.get("/api/search?q=" + m).get_json()
    if not j["items"]:
        continue
    mid = j["items"][0]["id"]
    w = cli.get("/api/word/%d" % mid).get_json()["word"]
    left = [x["word"] for x in w["similar"] if x["word"].lower() == word.lower()]
    print("  %-12s 形近里还有 %s：%s" % (m, word, left))

print("\n== 阅读替换里的同名词条 ==")
for r in con.execute("SELECT term, word_id FROM reading_synonyms WHERE lower(term)=lower(?)", (word,)):
    print("  ", r["term"], "word_id =", r["word_id"], "(None 表示词条没了但对照表条目保留)")
con.close()