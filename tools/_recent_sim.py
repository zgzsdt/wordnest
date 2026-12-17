import sqlite3

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

print("== similar_words 最新 12 行（按 id 倒序）==")
for r in c.execute(
        "select sw.id, sw.group_id, sw.word, sw.word_id, sw.ord, sg.reason "
        "from similar_words sw left join similar_groups sg on sg.id=sw.group_id "
        "order by sw.id desc limit 12"):
    print(f"  row#{r['id']:<6} 组#{r['group_id']:<6} {r['word']:<14} ord={r['ord']}  {r['reason']}")

print("\n== 手动维护过的组（reason='形近词组 · 手动维护'）==")
for r in c.execute("select id from similar_groups where reason='形近词组 · 手动维护' order by id desc limit 6"):
    mem = [x["word"] for x in c.execute(
        "select word from similar_words where group_id=? order by ord", (r["id"],))]
    print(f"  #{r['id']}: {' / '.join(mem)}")

print("\n== afford 相关组 ==")
for r in c.execute(
        "select distinct sg.id, sg.reason from similar_words sw "
        "join similar_groups sg on sg.id=sw.group_id where sw.word='afford'"):
    mem = [x["word"] for x in c.execute(
        "select word from similar_words where group_id=? order by ord", (r["id"],))]
    print(f"  #{r['id']} {r['reason']!r}: {' / '.join(mem)}")
c.close()