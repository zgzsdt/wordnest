import sqlite3
c = sqlite3.connect("words.db")

print("== 两个现有话题里，二级类为「历史、传统与文化」的词 ==")
for t in ["社会与发展", "人文与社会思想"]:
    rows = c.execute("select word, meaning, pos from words where theme=? and pos=? order by word collate nocase",
                     (t, "历史、传统与文化")).fetchall()
    print(f"\n【{t}】{len(rows)} 个")
    for w, m, p in rows:
        print(f"  {w:<16} {m}")

print("\n== 全库 pos='历史、传统与文化' 的词，以及它们当前挂的话题 ==")
rows = c.execute("select word, meaning, theme from words where pos=? order by word collate nocase",
                 ("历史、传统与文化",)).fetchall()
for w, m, th in rows:
    print(f"  {w:<16} {str(th):<28} {m}")
print("  合计", len(rows))

print("\n== 现有话题列表 ==")
for r in c.execute("select theme, count(*) n from words where theme<>'' group by theme order by n desc"):
    print(f"  {r[1]:>5}  {r[0]}")
c.close()