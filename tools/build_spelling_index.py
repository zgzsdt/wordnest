# -*- coding: utf-8 -*-
"""算「拼写高度相似」的邻居表，给词群图的形近束用。

补的是资料里没收录、但背单词时同样容易混的三类：

  ① 一个词里包着另一个 —— abroad 里的 road / broad，board 里的 keyboard
  ② 只差一个字母 —— 换一个（broad → bored）、多一个（broad → abroad）、少一个（abroad → broad）
  ③ 字母顺序换一下（变位）—— board 与 broad 是同一组字母换了个序

判定写在 relate() 里：子串 / 编辑距离 1 / 相邻交换 / 变位 / 变位差一个字母 /
整词只差两个字母（差异占比 ≤0.34，abroad ↔ bored 就是这一档）。

结果写成 data/spelling_neighbors.json：{word: [邻居, ...]}，**双向**——每条边两头都写全，
保证 a 的形近里有 b 时，b 的形近里也一定有 a。做法是各取前 8，再把「别人把我列进前 8」
的那一侧补回来，所以短词（out / care / east）会超过 8 个（最多 27）。
排序按分数、长度接近、字母序。app.py 的 /api/word 读它往形近里补，数据库不动 ——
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
    MAX_GROUP, load_words, osa, relate, set_word_universe,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")
OUT = os.path.join(ROOT, "data", "spelling_neighbors.json")
# 6 而不是 3：offend 里的 off 只差 3 个字母没问题，但 offspring(9)、outside(7)、
# underground(11) 这类要跟开头的 off / out / under 连上，得把窗口开宽。
# 真正的把关交给 relate() → contain_rel()：挖掉短词后剩下的是碎块就不认。
MAX_LEN_DIFF = 6


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    words = load_words(cur)
    word_of = {wid: w for wid, w in words}
    set_word_universe(word_of.values())     # contain_rel 判「剩下的块是不是词」要用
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

    # 「形近」是双向关系：fit 的形近里有 wit，wit 的形近里就必须有 fit。
    # 只按每词 top-8 截断做不到这一点 —— fit 的 8 个名额被 sit/pit/kit/hit/fix/fat/bit/outfit
    # 占满，排第 9 的 wit 挤不进来；而 wit 那边名额没满，于是 wit→fit 有、fit→wit 没有，
    # 全库 15% 的边都是这种单向边。做法：先各取前 8，再把「别人把我列进前 8」的那一侧
    # 补回来，保证每条边两头都成立。代价是短词（out / care / east）的名额会超过 8 个
    # （最多 27），这是对称必须付的账，总比一边看得见、一边看不见强。
    top = {}
    for wid, mates in nb.items():
        w = word_of[wid]
        top[wid] = set(sorted(mates, key=lambda x: (-mates[x],
                                                   abs(len(word_of[x]) - len(w)),
                                                   word_of[x]))[:MAX_GROUP])
    inbound = defaultdict(set)
    for wid, keep in top.items():
        for x in keep:
            inbound[x].add(wid)

    out = {}
    n_edge = 0
    for wid, mates in nb.items():
        w = word_of[wid]
        keep = top.get(wid, set()) | inbound[wid]
        ranked = sorted(keep, key=lambda x: (-mates[x],
                                             abs(len(word_of[x]) - len(w)),
                                             word_of[x]))
        out[w] = [word_of[x] for x in ranked]
        n_edge += len(ranked)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    size = os.path.getsize(OUT)
    print(f"写了 {len(out)} 个词、{n_edge} 条邻居写到 {os.path.relpath(OUT, ROOT)}（{size / 1024:.0f} KB）")

    # 对称性硬自查：任何 a 的邻居 b，b 的邻居里必须有 a，一条都不能漏
    asym = [(a, b) for a, ns in out.items() for b in ns
            if a not in set(out.get(b, ()))]
    degs = sorted(len(ns) for ns in out.values())
    print(f"对称自查：单向边 {len(asym)} 条（必须 0）；每词邻居 中位 {degs[len(degs) // 2]}、"
          f"95% {degs[int(len(degs) * 0.95)]}、最多 {degs[-1]}")
    if asym:
        print("  单向样例:", asym[:10])
        return 1

    for probe in ("offend", "off", "out", "over", "under", "end", "abroad", "broad",
                  "board", "bored", "road", "form", "from", "quiet", "quite", "school",
                  "wit", "fit"):
        print(f"  {probe}: " + " / ".join(out.get(probe, [])))


if __name__ == "__main__":
    sys.exit(main())