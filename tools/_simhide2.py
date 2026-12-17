"""验证「没有人工组、只有拼写邻居」的词，把形近全删掉后到底能不能删干净。

actress 就是这种情况：similar_words 里 0 条，形近只有 spelling_neighbors 给的 assert。
以前 _replace_similar 在这里 gid is None 且 clean 为空，直接 return，黑名单一条不写，
所以界面上「保存成功、assert 还在」。这个脚本在副本库上跑，不碰正式库。
"""
import os, sys, shutil, sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

TMP = os.path.join(os.environ.get("TEMP", "/tmp"), "wnsand")
os.makedirs(TMP, exist_ok=True)
COPY = os.path.join(TMP, "words.db")
shutil.copyfile(os.path.join(ROOT, "words.db"), COPY)
os.environ["WORDS_DB"] = COPY

import app as A

WID, WORD = 5829, "actress"


def shown(db):
    """复刻 /api/word 里 similar 的取法：组内成员 ∪ 拼写邻居，剔除黑名单。"""
    rows = db.execute(
        "SELECT DISTINCT sw.word FROM similar_words sw WHERE sw.group_id IN "
        "(SELECT group_id FROM similar_words WHERE word_id=? AND group_id IS NOT NULL) "
        "AND lower(sw.word)<>lower(?)", (WID, WORD)).fetchall()
    got = [r["word"] for r in rows]
    seen = {w.lower() for w in got}
    hidden = {r["word"].lower() for r in db.execute(
        "SELECT word FROM similar_hidden WHERE word_id=?", (WID,))}
    for w in A._spelling_neighbors(WORD):
        if w.lower() in seen or w.lower() in hidden:
            continue
        got.append(w)
        seen.add(w.lower())
    return got


def hidden_of(db, wid):
    return sorted(r["word"] for r in db.execute(
        "SELECT word FROM similar_hidden WHERE word_id=?", (wid,)))


db = sqlite3.connect(COPY)
db.row_factory = sqlite3.Row
db.isolation_level = None

print("0) 初始：页面能看到", shown(db), "｜黑名单", hidden_of(db, WID))

# 1) 用户把唯一的 assert 点掉，保存（提交空列表）
A._replace_similar(db, WID, WORD, [])
print("1) 全删并保存 → 页面看到", shown(db), "｜黑名单", hidden_of(db, WID))

# 2) 对面 assert 那边不该再挂着 actress
ow = db.execute("SELECT id FROM words WHERE word='assert' COLLATE NOCASE").fetchone()
oid = ow["id"] if ow else None
print("2) assert 的 id", oid, "｜它那边的黑名单", hidden_of(db, oid) if oid else None)

# 3) 再存一次，应该幂等（不重复插入、不会把黑名单洗掉）
A._replace_similar(db, WID, WORD, [])
print("3) 再保存一次 → 页面看到", shown(db), "｜黑名单", hidden_of(db, WID))

# 4) 把 assert 加回去（提交一条），应该能被放出来
A._replace_similar(db, WID, WORD, [{"word": "assert"}])
print("4) 加回 assert → 页面看到", shown(db), "｜黑名单", hidden_of(db, WID))
print("   组里现在有：", [r["word"] for r in db.execute(
    "SELECT word FROM similar_words WHERE word_id=?", (WID,))])
db.close()