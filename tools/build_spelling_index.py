# -*- coding: utf-8 -*-
"""算「拼写高度相似」的邻居表，给词群图的形近束用。

补的是资料里没收录、但背单词时同样容易混的三类：

  ① 一个词里包着另一个 —— abroad 里的 road / broad，board 里的 keyboard
  ② 只差一个字母 —— 换一个（broad → bored）、多一个（broad → abroad）、少一个（abroad → broad）
  ③ 字母顺序换一下（变位）—— board 与 broad 是同一组字母换了个序

判定写在 relate() 里：子串 / 编辑距离 1 / 相邻交换 / 变位 / 变位差一个字母 /
整词只差两个字母（差异占比 ≤0.34，abroad ↔ bored 就是这一档）。

结果写成 data/spelling_neighbors.json：{word: [[邻居, 分数], ...]}，每词最多 8 个，
按分数、长度接近、字母序排。app.py 的 /api/word 读它往形近里补，数据库不动 ——
形近词组是权威资料 + 人工维护的，不该被算法改写，补出来的只是图上多几个节点。

用法：python tools/build_spelling_index.py
"""
import json
import os
import sqlite3
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_similar_spelling import (  # noqa: E402
    MAX_GROUP, load_words, osa, relate,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")
OUT = os.path.join(ROOT, "data", "spelling_neighbors.json")
MAX_LEN_DIFF = 3


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    words = load_words(cur)
    word_of = {wid: w for wid, w in words}
    print(f"候选词 {len(words)} 个")

    by_len = defaultdict(list)
    for wid, w in words:
        by_len[len(w)].append(wid)

    nb = defaultdict(dict)
    lens = sorted(by_len)
    for L in lens:
        for d in range(0, MAX_LEN_DIFF + 1):
            M = L + d
            if M not in by_len:
                continue
            left, right = by_len[L], by_len[M]
            same = (d == 0)
            for i, id1 in enumerate(left):
                w1 = word_of[id1]
                start = i + 1 if same else 0
                for j in range(start, len(right)):
                    id2 = right[j]
                    s = relate(w1, word_of[id2])
                    if s:
                        nb[id1][id2] = s
                        nb[id2][id1] = s

    out = {}
    n_edge = 0
    for wid, mates in nb.items():
        w = word_of[wid]
        ranked = sorted(mates, key=lambda x: (-mates[x],
                                              abs(len(word_of[x]) - len(w)),
                                              word_of[x]))[:MAX_GROUP]
        out[w] = [word_of[x] for x in ranked]
        n_edge += len(ranked)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    size = os.path.getsize(OUT)
    print(f"写了 {len(out)} 个词、{n_edge} 条邻居写到 {os.path.relpath(OUT, ROOT)}（{size / 1024:.0f} KB）")

    for probe in ("abroad", "broad", "board", "bored", "road", "form", "from", "quiet", "quite", "school"):
        print(f"  {probe}: " + " / ".join(out.get(probe, [])))


if __name__ == "__main__":
    sys.exit(main())