import sqlite3
c = sqlite3.connect("words.db")
out = []
for t in ["社会与发展", "人文与社会思想"]:
    out.append(f"\n========== {t} ==========")
    rows = c.execute(
        "select word, meaning, pos, theme from words where theme=? order by word collate nocase",
        (t,)).fetchall()
    out.append(f"主标签 {len(rows)} 词\n")
    for w, m, p, th in rows:
        tag = "" if th == t else f"  [多标签: {th}]"
        out.append(f"  {w:<18} {m or ''}  [{p or ''}]{tag}")
open("tools/_two_themes_dump.txt", "w", encoding="utf-8").write("\n".join(out))
print("written", len(out), "lines")
c.close()