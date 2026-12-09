# -*- coding: utf-8 -*-
"""不调接口，直接用 DB + 拼写索引复刻 /api/word 里的 similar 列表。

用途：全库核对「形近束最多几个」「有没有超出 8 个」，以及给 audit_layout.py 准备新快照。
逻辑必须跟 app.py 的 api_word 保持一致：
  1) 先取该词所在所有形近组的成员（按 group_id、ord，去重，最多 12 条）
  2) 不足 8 个时，用 data/spelling_neighbors.json 里的拼写相似词补齐
"""
import json
import os
import sqlite3
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")
SPELL = os.path.join(ROOT, "data", "spelling_neighbors.json")
DUMP_IN = r"C:\Users\27916\edgetest\atlas_dump.json"
DUMP_OUT = r"C:\Users\27916\edgetest\atlas_dump2.json"


def build(con):
    groups = defaultdict(list)          # word(lower) -> [group_id]
    members = defaultdict(list)         # group_id -> [(word, meaning, word_id)]
    for r in con.execute(
            "SELECT sw.group_id, sw.word, sw.meaning, sw.word_id, sw.ord "
            "FROM similar_words sw ORDER BY sw.group_id, sw.ord"):
        members[r["group_id"]].append((r["word"], r["meaning"], r["word_id"]))
        groups[(r["word"] or "").lower()].append(r["group_id"])

    spell = json.load(open(SPELL, encoding="utf-8"))
    by_word = {}
    for r in con.execute("SELECT id, word, phonetic, pos, meaning FROM words"):
        by_word[(r["word"] or "").lower()] = r

    def similar_of(word):
        low = (word or "").lower()
        out, seen = [], set()
        for gid in groups.get(low, []):
            for w, m, wid in members[gid]:
                k = (w or "").lower()
                if k == low or k in seen:
                    continue
                seen.add(k)
                out.append({"word": w, "meaning": m or "", "group_id": gid,
                            "word_id": wid, "reason": ""})
                if len(out) >= 12:
                    break
            if len(out) >= 12:
                break
        if len(out) < 8:
            for w in spell.get(low, [])[:8 - len(out)]:
                k = w.lower()
                if k in seen:
                    continue
                r = by_word.get(k)
                if not r:
                    continue
                seen.add(k)
                out.append({"word": r["word"], "meaning": r["meaning"] or "",
                            "group_id": 0, "word_id": r["id"], "reason": "拼写相似"})
        return out
    return similar_of


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    similar_of = build(con)

    dist = Counter()
    over = []
    for r in con.execute("SELECT id, word FROM words"):
        n = len(similar_of(r["word"]))
        dist[n] += 1
        if n > 8:
            over.append((r["word"], n))

    print("形近节点数分布：")
    for k in sorted(dist):
        print(f"  {k:2d} 个 -> {dist[k]:5d} 个词")
    print(f"超过 8 个的词：{len(over)} 个", over[:10])

    # 给布局审计准备新快照：把 dump 里的 similar 换掉
    if os.path.exists(DUMP_IN):
        dump = json.load(open(DUMP_IN, encoding="utf-8"))
        n = 0
        for k, v in dump.items():
            w = v.get("word")
            if not w:
                continue
            v["similar"] = similar_of(w)
            n += 1
        json.dump(dump, open(DUMP_OUT, "w", encoding="utf-8"), ensure_ascii=False)
        print(f"快照已写到 {os.path.basename(DUMP_OUT)}（{n} 词，{os.path.getsize(DUMP_OUT)/1024/1024:.1f} MB）")

    for probe in ("abroad", "broad", "board", "bored", "road", "form", "from"):
        print(f"  {probe}: " + " / ".join(x["word"] for x in similar_of(probe)))


if __name__ == "__main__":
    main()