import sqlite3

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

print("== 这组词在 words 表里的 meaning ==")
for w in ["accord", "affect", "affection", "afford", "affordable", "effect", "effort"]:
    r = c.execute("select id, word, meaning, pos from words where word=? collate nocase", (w,)).fetchone()
    if r:
        print(f"  {w:<11} meaning={r['meaning']!r}  pos={r['pos']!r}")
    else:
        print(f"  {w:<11} 词库没有")

print("\n== similar_words 里这几行存的 meaning（图上/chip 用的是这份快照）==")
rows = c.execute(
    "select word, meaning, phonetic, pos, word_id from similar_words "
    "where group_id=3772 order by ord").fetchall()
for r in rows:
    print(f"  {r['word']:<11} meaning={r['meaning']!r} word_id={r['word_id']}")

print("\n== 全库 similar_words 里 meaning 为空的条数 ==")
n = c.execute("select count(*) from similar_words where coalesce(trim(meaning),'')=''").fetchone()[0]
t = c.execute("select count(*) from similar_words").fetchone()[0]
print(f"  {n} / {t}")
print("\n== 其中 word_id 有值（词库里有这个词）却 meaning 为空的前 15 条 ==")
for r in c.execute(
        "select sw.group_id, sw.word, sw.word_id, w.meaning as real_meaning "
        "from similar_words sw join words w on w.id=sw.word_id "
        "where coalesce(trim(sw.meaning),'')='' limit 15"):
    print(f"  组#{r['group_id']:<6} {r['word']:<14} 词库里的意思={r['real_meaning']!r}")
c.close()