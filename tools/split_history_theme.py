"""拆分「历史与文化」话题。

1. 从「人文与社会思想」挪出 20 个历史传统类词 → 新话题「历史与文化」
2. festival / monument / museum 三个多标签：人文标签换成历史与文化，保留旅游与文化
3. archeology（考古学）从「社会与发展」挪到「历史与文化」
4. 补挂漏挂的历史/纪念/传承类词
"""
import shutil
import sqlite3

shutil.copy2("words.db", "words.db.before-history-split.bak")

NEW = "历史与文化"
HUMAN = "人文与社会思想"
SOCIAL = "社会与发展"
TRAVEL = "旅游与文化"

c = sqlite3.connect("words.db")

# A. 单标签：人文 → 历史与文化
A = ["ancient", "antique", "civilisation", "civilise", "convention", "culture", "custom",
     "dynasty", "feudal", "heritage", "historic", "historical", "history", "medieval",
     "memorial", "primitive", "renaissance", "taboo", "thanksgiving", "tradition"]

# B. 多标签：人文 → 历史与文化，保留旅游与文化
B = ["festival", "monument", "museum"]

# C. 社会 → 历史与文化
C = ["archeology"]

# D. 补挂漏词
D = ["commemorate", "excavate", "legacy", "origin", "originate", "barbaric", "memento", "anniversary"]

def update_theme(word, new_theme):
    c.execute("UPDATE words SET theme=? WHERE word=? COLLATE NOCASE", (new_theme, word))

for w in A:
    r = c.execute("SELECT id, theme FROM words WHERE word=? COLLATE NOCASE", (w,)).fetchone()
    if r and r[1] == HUMAN:
        update_theme(w, NEW)
        print(f"  挪 A  {w}")
    else:
        print(f"  跳过 A {w}（现状 theme={r[1] if r else '库中无'}）")

for w in B:
    r = c.execute("SELECT id, theme FROM words WHERE word=? COLLATE NOCASE", (w,)).fetchone()
    if r and HUMAN in r[1].split(","):
        parts = [p for p in r[1].split(",") if p != HUMAN]
        if NEW not in parts:
            parts.append(NEW)
        update_theme(w, ",".join(parts))
        print(f"  挪 B  {w} → {','.join(parts)}")
    else:
        print(f"  跳过 B {w}（现状 theme={r[1] if r else '库中无'}）")

for w in C:
    r = c.execute("SELECT id, theme FROM words WHERE word=? COLLATE NOCASE", (w,)).fetchone()
    if r and r[1] == SOCIAL:
        update_theme(w, NEW)
        print(f"  挪 C  {w}")
    else:
        print(f"  跳过 C {w}（现状 theme={r[1] if r else '库中无'}）")

for w in D:
    r = c.execute("SELECT id, theme, meaning FROM words WHERE word=? COLLATE NOCASE", (w,)).fetchone()
    if not r:
        print(f"  补 D  {w} 库中无，跳过")
        continue
    if r[1]:
        print(f"  补 D  {w} 已有话题 {r[1]}，跳过")
        continue
    c.execute("UPDATE words SET theme=? WHERE id=?", (NEW, r[0]))
    print(f"  补 D  {w}  {r[2]}")

c.commit()

print("\n===== 迁移后各话题词数 =====")
for r in c.execute("SELECT theme, COUNT(*) n FROM words WHERE COALESCE(theme,'')<>'' GROUP BY theme ORDER BY n DESC"):
    print(f"  {r[1]:>5}  {r[0]}")

print("\n===== 新话题「历史与文化」名单 =====")
for r in c.execute("SELECT word, meaning, theme FROM words WHERE ','||theme||',' LIKE ? ORDER BY word COLLATE NOCASE",
                   ("%," + NEW + ",%",)):
    print(f"  {r[0]:<16} {r[2]:<22} {r[1]}")
c.close()