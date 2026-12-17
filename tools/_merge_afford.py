"""把 afford 那一簇形近词并成一个组，让它们互相都能看见。

现状（查库结果）：
  accord ↔ afford        在组 #2997（历史归组 · 编辑距离）
  affect / effect / affection / afford / effort   在组 #3772（考研 · 形近整理）
  affordable            不在任何组，只是拼写相似自动补出来的（afford → affordable）

所以只有 afford 能看到全部 6 个（它同时属于两个组，再加拼写补），
点 accord 只看到 1 个、点 effect 只看到 4 个 —— 看起来就是「没关联上」。
这里把它们并成一组，7 个词互相都是形近。
"""
import shutil
import sqlite3

shutil.copy("words.db", "words.db.before-mergeafford.bak")

MEMBERS = ["accord", "affect", "affection", "afford", "affordable", "effect", "effort"]
REASON = "考研 · 形近整理"

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

# 目标组：复用 3772（affect 那一组）
gid = 3772
if not c.execute("select 1 from similar_groups where id=?", (gid,)).fetchone():
    gid = c.execute("insert into similar_groups(reason) values(?)", (REASON,)).lastrowid
c.execute("update similar_groups set reason=? where id=?", (REASON, gid))

# 先把这几个词从其它组里摘出来，摘空的组顺手删掉
for w in MEMBERS:
    for g in c.execute(
            "select distinct group_id from similar_words where lower(word)=lower(?) "
            "and group_id is not null and group_id<>?", (w, gid)).fetchall():
        c.execute("delete from similar_words where group_id=? and lower(word)=lower(?)",
                  (g["group_id"], w))
        if not c.execute("select 1 from similar_words where group_id=?", (g["group_id"],)).fetchone():
            c.execute("delete from similar_groups where id=?", (g["group_id"],))
            print(f"  组 #{g['group_id']} 被摘空，已删除")

# 重写目标组
c.execute("delete from similar_words where group_id=?", (gid,))
for i, w in enumerate(MEMBERS):
    r = c.execute("select id, phonetic, pos, meaning from words where word=? collate nocase",
                  (w,)).fetchone()
    c.execute(
        "insert into similar_words(group_id, word_id, word, phonetic, pos, meaning, ord) "
        "values(?,?,?,?,?,?,?)",
        (gid, r["id"] if r else None, w, (r["phonetic"] or "") if r else "",
         (r["pos"] or "") if r else "", (r["meaning"] or "") if r else "", i))
c.commit()
print(f"\n组 #{gid} 现在：{' / '.join(MEMBERS)}")

print("\n== 每个词能看到谁 ==")
for w in MEMBERS:
    rows = [x["word"] for x in c.execute(
        "select distinct sw.word from similar_words sw where sw.group_id in "
        "(select group_id from similar_words where lower(word)=lower(?) and group_id is not null) "
        "and lower(sw.word)<>lower(?) order by sw.word", (w, w))]
    # 再加上拼写相似自动补的
    extra = [x["word"] for x in c.execute(
        "select word from words where word like ? and lower(word)<>lower(?) "
        "and substr(lower(word),1,?) = substr(lower(?),1,?)", ("%", w, 4, w, 4))][:0]
    print(f"  {w:<11} {len(rows)}: " + ", ".join(rows))
c.close()