import sqlite3

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

words = ["accord", "affect", "effect", "affection", "effort", "affordable",
         "effected", "effective", "efficient"]
print("== 这些词的 id 与所在形近组 ==")
for w in words:
    r = c.execute("select id from words where word=? collate nocase", (w,)).fetchone()
    if not r:
        print(f"  {w:<12} 词库没有")
        continue
    print(f"  {w:<12} id={r['id']}")
    for g in c.execute(
            "select distinct sg.id, sg.reason from similar_words sw "
            "join similar_groups sg on sg.id=sw.group_id "
            "where sw.word_id=? or sw.word=? collate nocase", (r["id"], w)):
        mem = [(x["word"], x["word_id"]) for x in c.execute(
            "select word, word_id from similar_words where group_id=? order by ord", (g["id"],))]
        print(f"     组 #{g['id']} reason={g['reason']!r}")
        print(f"       成员({len(mem)}): " + ", ".join(
            (f"{a}" if b else f"{a}(无id)") for a, b in mem))

print("\n== 全库最近改动的组（按 id 倒序前 5）==")
for g in c.execute("select id, reason from similar_groups order by id desc limit 5"):
    mem = [x["word"] for x in c.execute(
        "select word from similar_words where group_id=? order by ord", (g["id"],))]
    print(f"  #{g['id']} {g['reason']!r} -> {' / '.join(mem)}")

print("\n== 黑名单里有没有这几个词 ==")
for w in words:
    r = c.execute("select id from words where word=? collate nocase", (w,)).fetchone()
    if not r:
        continue
    rows = c.execute("select word from similar_hidden where word_id=?", (r["id"],)).fetchall()
    if rows:
        print(f"  {w}: " + ", ".join(x["word"] for x in rows))
c.close()