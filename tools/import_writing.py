# -*- coding: utf-8 -*-
"""导入作文句式（writing_phrases）。

数据来源：手写笔记两页——一页是书信 / 议论文的结构句，一页是高频词块。
分类按「写作文时的取用顺序」排：开篇 → 列举递进 → 转折对比 → 归纳收尾 →
书信套语 → 书信动词 → 高频词块；分类内部由接口按字母序返回。

words 列不手填：脚本把句式拆成单词，逐个去 words 表里查，查到的才记下来。
这样句子里出现的词在页面上能点进词群图，查不到的也不会变成死链。

用法：.venv\\Scripts\\python.exe tools\\import_writing.py
"""
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")

# (分类, 句式, 中文, 例句, 例句翻译, 备注)
DATA = [
    # ---------------- 开篇 ----------------
    ("开篇", "I am writing to tell you that…", "写信告诉你……",
     "I am writing to tell you that our school will hold an English speech contest.",
     "写信告诉你，我们学校要办一场英语演讲比赛。", "书信开头，最稳的一句"),

    ("开篇", "On the one hand, it is important for us to…", "一方面，我们……很重要",
     "On the one hand, it is important for us to invite you to join us.",
     "一方面，邀请你加入我们很重要。", "和 On the other hand 配对用"),

    # ---------------- 列举递进 ----------------
    ("列举递进", "First of all, …", "首先", "", "", "列举第一项"),
    ("列举递进", "Besides, …", "此外", "", "", "补充第二条理由"),
    ("列举递进", "What's more, …", "而且、更重要的是", "", "", "比 besides 语气更强"),
    ("列举递进", "Last but not least, …", "最后但同样重要的是", "", "", "收尾列举，写作加分"),
    ("列举递进", "In the first place, …", "首先", "", "", "比 first of all 更书面"),
    ("列举递进", "In the second place, …", "其次", "", "", "跟 in the first place 配对"),
    ("列举递进", "simultaneously", "同时地",
     "The two problems must be solved simultaneously.",
     "这两个问题必须同时解决。", "副词，连接两个同时发生的动作"),
    ("列举递进", "and so on", "等等", "", "", "列举收尾，别和 and so forth 混用"),

    # ---------------- 转折对比 ----------------
    ("转折对比", "On the other hand, there is no doubt that…", "另一方面，毫无疑问……",
     "On the other hand, there is no doubt that good service is important.",
     "另一方面，毫无疑问，好的服务很重要。", "和 On the one hand 配对"),

    ("转折对比", "On the other hand", "另一方面", "", "", "单独用也可以，前面不必有 on the one hand"),

    # ---------------- 归纳收尾 ----------------
    ("归纳收尾", "In short, …", "简而言之", "", "", "一段的收束句"),

    ("归纳收尾", "As your friend, I think…", "作为你的朋友，我认为……",
     "As your friend, I think you should take it into consideration.",
     "作为你的朋友，我觉得你应该考虑一下。", "书信里给建议时的软化说法"),

    ("归纳收尾", "You could take … into consideration.", "你可以考虑……",
     "You could take my suggestion into consideration.",
     "你可以考虑一下我的建议。", "比 you should 客气"),

    # ---------------- 书信套语 ----------------
    ("书信套语", "I would appreciate it if…", "如果……我将不胜感激",
     "I would appreciate it if you could reply before Friday.",
     "如果你能在周五前回复，我将不胜感激。", "提请求的标准句式，后面跟 could"),

    ("书信套语", "Looking forward to your reply.", "期待你的回复",
     "", "", "书信结尾"),

    ("书信套语", "I sincerely look forward to your early reply.", "衷心期待你早日回复",
     "", "", "书信结尾，比上一句更正式"),

    ("书信套语", "Yours truly,", "你真诚的（落款）", "", "", "书信落款，后面另起一行写名字"),

    # ---------------- 书信动词 ----------------
    ("书信动词", "congratulation", "祝贺",
     "Congratulations! You really deserve it.",
     "恭喜！这是你应得的。", "名词，平时多用复数 Congratulations"),

    ("书信动词", "recommendation", "推荐",
     "Thank you for your recommendation.",
     "谢谢你的推荐。", "名词，动词是 recommend"),

    ("书信动词", "complain about", "抱怨、投诉",
     "I am writing to complain about the noise from the construction site.",
     "写信是想投诉工地的噪音。", "投诉信开头常用"),

    ("书信动词", "thank", "感谢",
     "I am writing to thank you for your help.",
     "写信是想感谢你的帮助。", "thank sb for sth"),

    ("书信动词", "application", "申请",
     "I am writing to apply for the position.",
     "写信是想申请这个职位。", "名词；动词 apply for"),

    ("书信动词", "resignation", "辞职",
     "He handed in his resignation last week.",
     "他上周提交了辞呈。", "名词；动词 resign"),

    ("书信动词", "suggestion", "建议",
     "Thank you for your suggestion.",
     "谢谢你的建议。", "名词；动词 suggest"),

    # ---------------- 高频词块 ----------------
    ("高频词块", "critical and crucial", "至关重要的",
     "Time management is critical and crucial for exam preparation.",
     "时间管理对备考至关重要。", "两个近义词并列，加强语气"),

    ("高频词块", "safe and sound", "安然无恙",
     "All the students arrived safe and sound.",
     "所有学生都安然无恙地到了。", "押头韵，写作加分"),

    ("高频词块", "develop the spirit of persistence and perseverance", "培养坚持不懈的精神",
     "We should develop the spirit of persistence and perseverance.",
     "我们应该培养坚持不懈的精神。", "议论文谈品质时的现成句"),
]

CAT_ORDER = ["开篇", "列举递进", "转折对比", "归纳收尾", "书信套语", "书信动词", "高频词块"]

# 和 app.py 的 WRITING_STOP 保持一致：功能词不挂标签，一条最多 6 个
STOP = set("""
a an the and or but if of to in on at for from with by as
is are was were be been being am do does did done doing
have has had having will would shall should can could may might must need
not no so than that this these those it its they them their there here
you your yours we our ours us he him his she her hers i me my mine
who whom whose which what when where why how
all any some each every both few many much more most other another such own same
too very just also only then once up down off over under again further
about into onto upon within without through during before after above below
between among against along across behind beyond toward towards per via
""".split())


def main():
    conn = sqlite3.connect(DB, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("""
    CREATE TABLE IF NOT EXISTS writing_phrases (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        cat        TEXT NOT NULL,
        phrase     TEXT NOT NULL,
        meaning    TEXT DEFAULT '',
        example    TEXT DEFAULT '',
        example_zh TEXT DEFAULT '',
        note       TEXT DEFAULT '',
        words      TEXT DEFAULT '',
        created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
        created_at TEXT DEFAULT (datetime('now','localtime'))
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS ix_wp_cat ON writing_phrases(cat)")

    # 库内所有单词，用来给句式自动挂关联词
    vocab = {r["word"].lower() for r in conn.execute("SELECT word FROM words")}

    old = conn.execute("SELECT COUNT(*) FROM writing_phrases").fetchone()[0]
    conn.execute("DELETE FROM writing_phrases")

    n_word_link = 0
    for cat, phrase, meaning, example, example_zh, note in DATA:
        # 拆词：只认 3 个字母以上、纯字母的词，避免 a / of / to 这种噪音
        toks = [t.lower() for t in re.findall(r"[A-Za-z]{3,}", phrase + " " + example)]
        linked = []
        for t in toks:
            if t in vocab and t not in linked and t not in STOP:
                linked.append(t)
        linked = linked[:6]
        if linked:
            n_word_link += 1
        conn.execute(
            "INSERT INTO writing_phrases(cat,phrase,meaning,example,example_zh,note,words) "
            "VALUES (?,?,?,?,?,?,?)",
            (cat, phrase, meaning, example, example_zh, note, ",".join(linked)))

    conn.commit()

    print("原来的 %d 条已清空，重新导入 %d 条" % (old, len(DATA)))
    print("其中 %d 条自动挂上了库内单词" % n_word_link)
    print()
    for cat in CAT_ORDER:
        rows = conn.execute("SELECT phrase, words FROM writing_phrases WHERE cat=? ORDER BY phrase COLLATE NOCASE",
                            (cat,)).fetchall()
        print("  %-6s %2d 条" % (cat, len(rows)))
    miss = conn.execute("SELECT COUNT(*) FROM writing_phrases").fetchone()[0]
    if miss != len(DATA):
        print("!! 条数对不上：库里 %d，源数据 %d" % (miss, len(DATA)))
        sys.exit(1)
    conn.close()


if __name__ == "__main__":
    main()