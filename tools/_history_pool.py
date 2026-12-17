import sqlite3
c = sqlite3.connect("words.db")

print("== 全库 pos='历史、传统与文化' 中没挂任何话题的 ==")
for r in c.execute("select word, meaning, theme from words where pos=? and coalesce(theme,'')=''",
                  ("历史、传统与文化",)):
    print("  ", r)

print("\n== 没挂话题的词，按 pos 统计（前 30） ==")
rows = c.execute("select pos, count(*) n from words where coalesce(theme,'')='' group by pos order by n desc limit 30").fetchall()
for p, n in rows:
    print(f"  {n:>5}  {p}")

print("\n== 没挂话题的词里，词义/释义含历史/文化/传统/古代/文明/王朝/遗产/纪念 的 ==")
for r in c.execute("select word, meaning, pos from words where coalesce(theme,'')='' and "
                   "(meaning like '%历史%' or meaning like '%文化%' or meaning like '%传统%' or "
                   "meaning like '%古代%' or meaning like '%文明%' or meaning like '%王朝%' or "
                   "meaning like '%遗产%' or meaning like '%纪念%' or meaning like '%祖先%' or "
                   "meaning like '%古老%' or meaning like '%古%' or meaning like '%文物%') order by word collate nocase"):
    print(f"  {r[0]:<18} {r[2] or '':<20} {r[1]}")
c.close()