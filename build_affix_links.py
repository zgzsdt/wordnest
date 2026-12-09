# -*- coding: utf-8 -*-
"""把"词 → 词根词缀"预先算进 word_affixes 关联表。

为什么要预计算：前端原来的做法是拿到全库单词后逐个 startsWith / includes 匹配，
5657 个词 × 140 个词缀在浏览器里跑，慢且只能匹配当前已加载的词。
放到入库阶段算一次，查询就变成一条带索引的 JOIN，点开任意词根都是毫秒级。

run:  .venv\\Scripts\\python.exe build_affix_links.py
"""
import db as dbm


def match(word, prefixes, suffixes, roots):
    w = word.lower()
    out = []                     # (kind, affix, pos_in)
    if len(w) < 4:
        return out
    for p in prefixes:           # 按长度倒序，优先匹配长前缀
        if w.startswith(p) and len(w) - len(p) >= 3:
            out.append(("prefix", p, "head"))
            break
    for s in suffixes:
        if w.endswith(s) and len(w) - len(s) >= 3:
            out.append(("suffix", s, "tail"))
            break
    hit = 0
    for r in roots:              # 按长度倒序，优先匹配长词根
        if r in w and len(r) >= 3:
            if w.startswith(r):
                pos = "head"
            elif w.endswith(r):
                pos = "tail"
            else:
                pos = "middle"
            out.append(("root", r, pos))
            hit += 1
            if hit >= 3:
                break
    return out


def build(conn, verbose=True):
    rows = conn.execute("SELECT id, kind, affix FROM affixes").fetchall()
    buckets = {"prefix": [], "suffix": [], "root": []}
    for r in rows:
        buckets.setdefault(r["kind"], []).append(r["affix"])
    for k in buckets:
        buckets[k] = sorted(set(buckets[k]), key=len, reverse=True)
    affix_id = {(r["kind"], r["affix"]): r["id"] for r in rows}

    words = conn.execute("SELECT id, word FROM words").fetchall()
    payload = []
    for w in words:
        for kind, affix, pos_in in match(w["word"], buckets["prefix"],
                                         buckets["suffix"], buckets["root"]):
            aid = affix_id.get((kind, affix))
            if aid:
                payload.append((w["id"], aid, kind, pos_in))
    conn.executemany(
        "INSERT OR IGNORE INTO word_affixes(word_id, affix_id, kind, pos_in) "
        "VALUES (?,?,?,?)", payload)
    conn.commit()
    if verbose:
        print("word_affixes rows:", conn.execute(
            "SELECT COUNT(*) FROM word_affixes").fetchone()[0])
    return len(payload)


def run():
    dbm.init_db()
    conn = dbm.connect()
    try:
        build(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    run()