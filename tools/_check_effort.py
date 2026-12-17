import sqlite3
c = sqlite3.connect("words.db")

print("== effort 现状 ==")
for r in c.execute("select id, word, phonetic, pos, meaning from words where word='effort'"):
    print("  words:", r)
for r in c.execute("select id, group_id, word, meaning from similar_words where word='effort'"):
    print("  similar_words:", r)

print("\n== 词库里释义含「力气」或「精力」的词 ==")
rows = c.execute("select id, word, meaning from words "
                 "where meaning like '%力气%' or meaning like '%精力%' order by word").fetchall()
for r in rows:
    print(f"  {r[0]:<6} {r[1]:<14} {r[2]}")
print(f"  共 {len(rows)} 个")

print("\n== energy / strength / vigor / vigour / force / power 是否存在 ==")
for w in ["energy", "strength", "vigor", "vigour", "force", "power", "stamina"]:
    r = c.execute("select id, meaning from words where word=? collate nocase", (w,)).fetchone()
    print(f"  {w:<10} {r}")
c.close()