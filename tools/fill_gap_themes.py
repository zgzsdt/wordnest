"""人文与社会思想、社会与发展 两个话题补漏挂的本题材词。
只挂 theme 为空的词；已有话题的不动。幂等可重跑。
"""
import shutil
import sqlite3

shutil.copy2("words.db", "words.db.before-gap.bak")

HUMAN = {
    "deity": "宗教、信仰与仪式",
    "devotion": "宗教、信仰与仪式",
    "apparition": "宗教、信仰与仪式",
    "dramatist": "文学、戏剧与影视",
    "caricature": "文学、戏剧与影视",
    "haiku": "文学、戏剧与影视",
    "broadsheet": "新闻媒体与出版",
    "newsman": "新闻媒体与出版",
    "publicize": "新闻媒体与出版",
    "hype": "新闻媒体与出版",
    "conceptual": "信念、观点与哲学思想",
    "contention": "信念、观点与哲学思想",
}
SOCIAL = {
    "detainee": "犯罪、惩罚与监狱",
    "internee": "犯罪、惩罚与监狱",
    "unlawful": "法律、法规与司法",
    "antisocial": "社会、群体与公共事务",
    "underclass": "社会、群体与公共事务",
    "upper-class": "社会、群体与公共事务",
    "workforce": "工作、就业与职业生涯",
    "educator": "教学、学习与培训",
    "lecturer": "教学、学习与培训",
    "instructor": "教学、学习与培训",
    "academy": "教育机构与设施",
    "midterm": "考试、测验与成绩",
    "exam": "考试、测验与成绩",
    "cram": "教学、学习与培训",
    "sabbatical": "教学、学习与培训",
    "townhouse": "城市、乡村与社区",
    "graffiti": "城市、乡村与社区",
    "double-decker": "城市、乡村与社区",
}

c = sqlite3.connect("words.db")
added = skip = 0

def fill(word, theme, pos):
    global added, skip
    r = c.execute("select id, theme, pos from words where word=? collate nocase", (word,)).fetchone()
    if not r:
        print(f"  跳过 {word}：库中无"); skip += 1; return
    if r[1]:
        print(f"  跳过 {word}：已有话题 {r[1]}"); skip += 1; return
    c.execute("update words set theme=?, pos=? where id=?", (theme, pos, r[0]))
    added += 1
    print(f"  补入 {word:<15} → {theme} / {pos}")

print("===== 人文与社会思想 =====")
for w, p in HUMAN.items():
    fill(w, "人文与社会思想", p)
print("\n===== 社会与发展 =====")
for w, p in SOCIAL.items():
    fill(w, "社会与发展", p)

c.commit()
print(f"\n新增 {added}，跳过 {skip}")

print("\n===== 话题词数（API 口径） =====")
cnt = {}
for th, n in c.execute("select theme, count(*) from words where coalesce(theme,'')<>'' group by theme"):
    for p in th.split(","):
        if p: cnt[p] = cnt.get(p, 0) + n
for k, v in sorted(cnt.items(), key=lambda x: -x[1]):
    print(f"  {v:>5}  {k}")
c.close()