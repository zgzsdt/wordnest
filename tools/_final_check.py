import sqlite3
c = sqlite3.connect("words.db")
for t in ["历史与文化", "人文与社会思想", "社会与发展"]:
    print(f"\n===== {t} =====")
    for p, n in c.execute("SELECT pos, COUNT(*) n FROM words WHERE ','||theme||',' LIKE ? GROUP BY pos ORDER BY n DESC",
                          (f"%,{t},%",)):
        print(f"  {n:>4}  {p}")
print("\n== 本轮补入的词复核 ==")
for w in ["deity","devotion","apparition","dramatist","caricature","haiku","broadsheet","newsman",
          "publicize","hype","conceptual","contention","detainee","internee","unlawful","antisocial",
          "underclass","upper-class","workforce","educator","lecturer","instructor","academy",
          "midterm","exam","cram","sabbatical","townhouse","graffiti","double-decker"]:
    r = c.execute("select theme, pos from words where word=? collate nocase", (w,)).fetchone()
    print(f"  {w:<15} {r[0]:<14} {r[1] or ''}")
c.close()