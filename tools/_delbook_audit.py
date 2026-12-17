"""「删除此词」和单词本四个按钮的批量体检（副本库）。

删除：DELETE 之后词条没了、搜索不到、子表不留孤儿、别人形近里不残留。
单词本：加入 / 收藏 / 标记学习中 / 移出，四步每步都要在 GET 里看到变化。
"""
import os, sys, shutil, sqlite3, json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
TMP = os.path.join(os.environ.get("TEMP", "/tmp"), "wnbatch")
os.makedirs(TMP, exist_ok=True)
COPY = os.path.join(TMP, "words_delbook.db")
shutil.copyfile(os.path.join(ROOT, "words.db"), COPY)
os.environ["WORDS_DB"] = COPY

import app as A

con = sqlite3.connect(COPY)
con.row_factory = sqlite3.Row
uid = con.execute("SELECT id FROM users ORDER BY id LIMIT 1").fetchone()[0]
# 挑 20 个「有邻居、有形近、有近义」的词来删，最容易暴露残留
targets = [dict(r) for r in con.execute(
    "SELECT w.id, w.word FROM words w WHERE EXISTS(SELECT 1 FROM similar_words s WHERE s.word_id=w.id) "
    "AND EXISTS(SELECT 1 FROM word_synonyms y WHERE y.word_id=w.id) ORDER BY w.id DESC LIMIT 20")]
booker = [dict(r) for r in con.execute(
    "SELECT id, word FROM words WHERE id NOT IN (SELECT word_id FROM user_words) ORDER BY id DESC LIMIT 30")]
con.close()

cli = A.app.test_client()
with cli.session_transaction() as ss:
    ss["user_id"] = uid

fails = []
print("== 删除此词 ==")
for t in targets:
    wid, word = t["id"], t["word"]
    st = cli.delete("/api/word/%d" % wid).status_code
    if st != 200:
        fails.append(("DELETE " + word, "200", st))
        continue
    if cli.get("/api/word/%d" % wid).status_code != 404:
        fails.append((word, "删除后应 404", "还能读到"))
    s = cli.get("/api/search?q=" + word).get_json()
    if any(x["word"].lower() == word.lower() for x in s["items"]):
        fails.append((word, "搜索应为空", "还搜得到"))
    con = sqlite3.connect(COPY)
    for tb in ("word_senses", "word_synonyms", "word_collocations"):
        n = con.execute('select count(*) from "%s" where word_id=?' % tb, (wid,)).fetchone()[0]
        if n:
            fails.append((word, tb + " 应无孤儿", n))
    left = con.execute("select count(*) from similar_words where word_id=?", (wid,)).fetchone()[0]
    if left:
        fails.append((word, "similar_words 应无残留", left))
    con.close()
print("  测 %d 个，失败项 %d" % (len(targets), len([f for f in fails])))

print("== 单词本四步 ==")
before_fail = len(fails)
for t in booker:
    wid, word = t["id"], t["word"]
    def post(action, **kw):
        body = {"word_id": wid, "action": action}
        body.update(kw)
        return cli.post("/api/book", json=body)
    r = post("add")
    j = cli.get("/api/word/%d" % wid).get_json()["word"]
    if r.status_code != 200 or not j["saved"]:
        fails.append((word, "加入单词本", "saved=%s st=%s" % (j["saved"], r.status_code)))
    r = post("star")
    j = cli.get("/api/word/%d" % wid).get_json()["word"]
    if r.status_code != 200 or not j["starred"]:
        fails.append((word, "收藏", "starred=%s st=%s" % (j["starred"], r.status_code)))
    r = post("status", status="learning")
    j = cli.get("/api/word/%d" % wid).get_json()["word"]
    if r.status_code != 200 or j["status"] != "learning":
        fails.append((word, "标记学习中", "status=%s st=%s" % (j["status"], r.status_code)))
    r = post("remove")
    j = cli.get("/api/word/%d" % wid).get_json()["word"]
    if r.status_code != 200 or j["saved"]:
        fails.append((word, "移出单词本", "saved=%s st=%s" % (j["saved"], r.status_code)))

print("  测 %d 个词 × 4 步，失败项 %d" % (len(booker), len(fails) - before_fail))
print("\n== 总失败 %d ==" % len(fails))
for f in fails[:30]:
    print("  ✗", f)