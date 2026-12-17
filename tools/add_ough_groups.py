import shutil
import sqlite3

shutil.copy("words.db", "words.db.before-ough.bak")
print("备份 → words.db.before-ough.bak\n")

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row


def info(w):
    r = c.execute(
        "select id, word, phonetic, pos, meaning from words where word=? collate nocase", (w,)
    ).fetchone()
    if r:
        return {"id": r["id"], "word": r["word"], "phonetic": r["phonetic"] or "",
                "pos": r["pos"] or "", "meaning": r["meaning"] or ""}
    return {"id": None, "word": w, "phonetic": "", "pos": "", "meaning": ""}


def add_members(gid, words):
    have = {r["word"].lower() for r in c.execute(
        "select word from similar_words where group_id=?", (gid,))}
    mx = c.execute("select coalesce(max(ord),0) from similar_words where group_id=?", (gid,)).fetchone()[0]
    added = []
    for w in words:
        if w.lower() in have:
            continue
        i = info(w)
        mx += 1
        c.execute(
            "insert into similar_words(group_id,word_id,word,phonetic,pos,meaning,ord) "
            "values(?,?,?,?,?,?,?)",
            (gid, i["id"], i["word"], i["phonetic"], i["pos"], i["meaning"], mx))
        added.append(w)
    return added


print("=== 方向一：th 系（复用组 #3713）===")
c.execute("update similar_groups set reason='ough 家族 · th 系' where id=3713")
a = add_members(3713, ["ought", "rough", "thought", "though", "although",
                       "through", "thorough", "throughout"])
print("  补入:", a or "无（已在组内）")

print("\n=== 方向二：非 th 系（新建组）===")
gid_b = c.execute("insert into similar_groups(reason) values('ough 家族 · 非 th 系')").lastrowid
b = add_members(gid_b, ["ought", "rough", "cough", "drought",
                        "tough", "plough", "enough"])
print(f"  新组 #{gid_b}，成员:", b)
c.commit()

print("\n=== 结果核对 ===")
for gid in (3713, gid_b):
    r = c.execute("select reason from similar_groups where id=?", (gid,)).fetchone()
    ws = [x["word"] for x in c.execute(
        "select word from similar_words where group_id=? order by ord", (gid,))]
    print(f"  组#{gid} [{r['reason']}] {len(ws)} 词：{' / '.join(ws)}")

print("\n=== 每个词现在能看到几个形近（模拟接口去重后）===")
for w in ["ought", "rough", "thought", "though", "although", "through",
          "thorough", "throughout", "cough", "drought", "tough", "plough", "enough"]:
    rows = c.execute(
        """select sw.word from similar_words sw
           where sw.group_id in (select group_id from similar_words where word=? collate nocase
                                 and group_id is not null)
             and lower(sw.word)<>lower(?)""", (w, w)).fetchall()
    seen, out = set(), []
    for x in rows:
        k = x["word"].lower()
        if k not in seen:
            seen.add(k)
            out.append(x["word"])
    print(f"  {w:<12} ({len(out)}) {' / '.join(out)}")
c.close()