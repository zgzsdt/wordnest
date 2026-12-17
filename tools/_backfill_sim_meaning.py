"""把形近词条里空着的汉语意思补回来。

similar_words 是「快照」——存的是当初加进组时的词名/音标/释义，
编辑弹窗保存时如果释义框是空的，就会把原来那份意思冲掉，
于是 chip 上只剩一个英文词（effort 就是这样变得光秃秃的）。

这里按 word_id 回词库补：词库里有的直接用它的 meaning / phonetic，
词库没有的（word_id 为空）只能留空。
"""
import sqlite3

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

before = c.execute(
    "select count(*) from similar_words where coalesce(trim(meaning),'')=''").fetchone()[0]
print(f"补之前空释义：{before} 条")

rows = c.execute(
    "select sw.id, sw.word, w.meaning, w.phonetic, sw.phonetic as sp, sw.pos as spos, w.pos as wpos "
    "from similar_words sw join words w on w.id = sw.word_id "
    "where coalesce(trim(sw.meaning),'')=''").fetchall()
print(f"其中能从词库补的：{len(rows)} 条")
for r in rows:
    c.execute(
        "update similar_words set meaning=?, phonetic=case when coalesce(trim(phonetic),'')='' "
        "then ? else phonetic end, pos=case when coalesce(trim(pos),'')='' then ? else pos end "
        "where id=?",
        ((r["meaning"] or "").strip(), (r["phonetic"] or "").strip(),
         (r["wpos"] or "").strip(), r["id"]))
    print(f"  {r['word']:<12} → {r['meaning']!r}")

c.commit()
after = c.execute(
    "select count(*) from similar_words where coalesce(trim(meaning),'')=''").fetchone()[0]
print(f"\n补之后空释义：{after} 条（剩下的都是词库里没有这个词）")
c.close()