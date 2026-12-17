"""验证「删掉形近词真的删掉」：
housework 的形近 = 人工组(house/homework/work) ∪ 拼写邻居(house/work)。
这里模拟一次保存（只删 work），看黑名单有没有记住、重新加载还会不会冒出来。
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as A

DB = "words.db"
WID, WORD = 2597, "housework"


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def shown(db):
    """复刻 /api/word 里 similar 的取法（组内成员 + 拼写邻居，去掉黑名单）。"""
    rows = db.execute(
        "SELECT DISTINCT sw.word FROM similar_words sw WHERE sw.group_id IN "
        "(SELECT group_id FROM similar_words WHERE word_id=? AND group_id IS NOT NULL) "
        "AND lower(sw.word)<>lower(?) ORDER BY sw.word", (WID, WORD)).fetchall()
    got = [r["word"] for r in rows]
    seen = {w.lower() for w in got}
    hidden = {r["word"] for r in db.execute(
        "SELECT word FROM similar_hidden WHERE word_id=?", (WID,)).fetchall()}
    for w in A._spelling_neighbors(WORD):
        if w.lower() in seen or w.lower() in hidden:
            continue
        got.append(w)
        seen.add(w.lower())
    return got


db = conn()
print("1) 现在能看到：", shown(db))

items = [{"word": "homework"}, {"word": "house"}]     # 用户点 × 删掉 work 后的列表
A._replace_similar(db, WID, WORD, items)
db.commit()
print("2) 保存（去掉 work）后：", shown(db))
print("   黑名单：", [r["word"] for r in db.execute(
    "SELECT word FROM similar_hidden WHERE word_id=?", (WID,)).fetchall()])

A._replace_similar(db, WID, WORD, items)
db.commit()
print("3) 再保存一次（幂等）：", shown(db))

items.append({"word": "work"})                        # 再把 work 加回去
A._replace_similar(db, WID, WORD, items)
db.commit()
print("4) 把 work 加回来：", shown(db))
print("   黑名单：", [r["word"] for r in db.execute(
    "SELECT word FROM similar_hidden WHERE word_id=?", (WID,)).fetchall()])