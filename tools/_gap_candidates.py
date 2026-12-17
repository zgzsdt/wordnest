import sqlite3
c = sqlite3.connect("words.db")
HUMAN = ["deity","devotion","apparition","dramatist","caricature","haiku",
         "broadsheet","newsman","newspapers","publicize","hype","conceptual","contention",
         "mysterious","mystery"]
SOCIAL = ["detainee","internee","unlawful","antisocial","underclass","upper-class",
          "workforce","educator","lecturer","instructor","academy","midterm","exam",
          "cram","sabbatical","townhouse","graffiti","double-decker"]

def show(w):
    r = c.execute("select id, meaning, pos, theme from words where word=? collate nocase", (w,)).fetchone()
    if not r:
        print("  %-15s 库中无" % w); return
    theme = r[3] or "空"; pos = r[2] or ""
    print("  %-15s theme=%-14s pos=%-18s %s" % (w, theme, pos, r[1]))

print("== 人文候选 ==")
for w in HUMAN: show(w)
print("\n== 社会候选 ==")
for w in SOCIAL: show(w)
c.close()