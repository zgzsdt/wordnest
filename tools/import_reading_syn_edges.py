# -*- coding: utf-8 -*-
"""把「阅读替换」那张 786 条的对照表，逐条落进词群图（kind='replace'）。

现状：`#/syn` 页上是完整的对照表，但词群图上只有 20 条`kind='replace'`，等于这张表
大部分「没遍历到」——两个词在同一个中文义下、文章里能互相替换，点上图却看不到。

规则（只做确定的）：
  · 同一个中文义（同一个 cat）内的条目两两互加，双向都写；
  · 只处理能在 `words` 里找到的条目，词组（`build up`）跳过；
  · 挂到释义和这条中文义最像的那个义项上（汉字重合），没有义项就先补一个；
  · 这两个词之间已经有任何关系（近义/同类/替换）就不重复写。

用法：python tools/import_reading_syn_edges.py [--dry]
"""
import argparse
import os
import sqlite3
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")


def overlap(a, b):
    sa = set(ch for ch in (a or "") if "\u4e00" <= ch <= "\u9fa5")
    sb = set(ch for ch in (b or "") if "\u4e00" <= ch <= "\u9fa5")
    return len(sa & sb)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT cat, term, zh, word_id FROM reading_synonyms").fetchall()
    groups = defaultdict(list)
    for r in rows:
        groups[r["cat"]].append(r)

    # 已有关系（任一方向任一 kind），用于去重
    have = set()
    for r in con.execute("SELECT w.word a, s.syn_word b FROM word_synonyms s JOIN words w ON w.id=s.word_id"):
        have.add((r["a"].lower(), (r["b"] or "").strip().lower()))

    plan, skipped_phrase, skipped_have, skipped_loose = [], 0, 0, 0
    for cat, items in groups.items():
        w = []
        for it in items:
            wid = it["word_id"]
            if not wid:
                skipped_phrase += 1
                continue
            w.append((wid, (it["term"] or "").strip(), (it["zh"] or "").strip()))
        for i in range(len(w)):
            for j in range(len(w)):
                if i == j:
                    continue
                a, b = w[i], w[j]
                if (a[1].lower(), b[1].lower()) in have:
                    skipped_have += 1
                    continue
                # 同组里也有松的（保持 组里放 balance「平衡；余额」），两条中文义
                # 一个汉字都不重合就不连，免得把不相干的词拽到一起
                if overlap(a[2], b[2]) < 2 and not (
                        a[2] and b[2] and (a[2] in b[2] or b[2] in a[2])):
                    skipped_loose += 1
                    continue
                plan.append((a, b, cat))

    print("组 %d 个；能落图的条目 %d 个；要补的边 %d 条（已存在 %d，中文义不重合 %d，词组 %d）"
          % (len(groups), sum(len([x for x in v if x["word_id"]]) for v in groups.values()),
             len(plan), skipped_have, skipped_loose, skipped_phrase))
    if args.dry:
        for a, b, cat in plan[:12]:
            print("   [%s] %s → %s" % (cat, a[1], b[1]))
        return 0

    for a, b, cat in plan:
        (awid, aword, azh), (bwid, bword, bzh) = a, b
        senses = con.execute("SELECT id, meaning FROM word_senses WHERE word_id=? "
                             "ORDER BY sense_no, id", (awid,)).fetchall()
        sid, smean = None, ""
        if senses:
            best = max(senses, key=lambda s: overlap(s["meaning"], azh))
            sid, smean = best["id"], (best["meaning"] or "")
        con.execute("INSERT INTO word_synonyms(word_id, sense_id, meaning, syn_word, syn_meaning, kind) "
                    "VALUES (?,?,?,?,?,'replace')",
                    (awid, sid, smean or azh, bword, bzh))
        have.add((aword.lower(), bword.lower()))
    con.commit()

    total = con.execute("SELECT COUNT(*) FROM word_synonyms WHERE kind='replace'").fetchone()[0]
    print("写入完成，kind='replace' 现在 %d 条；近义总行 %d"
          % (total, con.execute("SELECT COUNT(*) FROM word_synonyms").fetchone()[0]))
    return 0


if __name__ == "__main__":
    sys.exit(main())