# -*- coding: utf-8 -*-
"""修「义项挂错」：阅读替换的边落到词上时，如果这个词现有义项和这条中文义对不上，
就按中文义聚成一两类，补成新的义项再把边挪过去。

举例：black 只有义项「黑色的」，但它在阅读替换里属于「拒绝」组（black = 抵制、拒绝），
deny / refuse / reject / decline 就挂在「黑色的」下面。这里给 black 补第 2 个义项「抵制；拒绝」。

聚类是为了不让义项炸开：big 的 5 条边（至关重要的；决定性的 / 重要的 / 重要性 / …）
汉字重合度够，合并成 1 个「重要的」，而不是补出 5 个几乎一样的义项。

只动 kind='replace'。

用法：python tools/fix_replace_sense.py [--dry]
"""
import argparse
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")
POS_PREFIX = ("n.", "v.", "adj.", "adv.", "prep.", "conj.", "vt.", "vi.", "a.")


def ov(a, b):
    sa = set(ch for ch in (a or "") if "\u4e00" <= ch <= "\u9fa5")
    sb = set(ch for ch in (b or "") if "\u4e00" <= ch <= "\u9fa5")
    return len(sa & sb)


def clean(s):
    s = (s or "").strip()
    for p in POS_PREFIX:
        if s.startswith(p):
            s = s[len(p):].strip()
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT s.id, s.word_id, s.syn_meaning, s.syn_word, se.meaning smeaning, w.word "
        "FROM word_synonyms s JOIN word_senses se ON se.id=s.sense_id "
        "JOIN words w ON w.id=s.word_id "
        "WHERE s.kind='replace' AND TRIM(COALESCE(s.syn_meaning,''))<>''").fetchall()
    todo = [r for r in rows if ov(r["smeaning"], r["syn_meaning"]) == 0]
    print("replace 边 %d 条，义项对不上的 %d 条" % (len(rows), len(todo)))

    byw = {}
    for r in todo:
        byw.setdefault(r["word_id"], []).append(r)

    created = moved = 0
    skipped_multi = []
    for wid, items in byw.items():
        clusters = []          # [(代表义, [行…])]
        for it in sorted(items, key=lambda x: len(clean(x["syn_meaning"]))):
            why = clean(it["syn_meaning"])
            for c in clusters:
                if ov(c[0], why) >= 2:
                    c[1].append(it)
                    break
            else:
                clusters.append([why, [it]])
        if len(clusters) > 1:
            # 一个词同时对上好几个中文义（material 既属「重大的」组又属「重要性」组）。
            # 只把最大的一组单独立义项，剩下的仍留在原义项下，免得一个词补出四五条近义义项。
            clusters.sort(key=lambda c: -len(c[1]))
            rest = clusters[1:]
            clusters = clusters[:1]
            skipped_multi.append((items[0]["word"], [c[0] for c in rest]))
        for why, group in clusters:
            exist = con.execute("SELECT id FROM word_senses WHERE word_id=? AND TRIM(meaning)=?",
                                (wid, why)).fetchone()
            if exist:
                sid = exist["id"]
            else:
                no = con.execute("SELECT COALESCE(MAX(sense_no),0)+1 FROM word_senses "
                                 "WHERE word_id=?", (wid,)).fetchone()[0]
                print("  %-12s 义项 %d「%s」← %d 条边" % (group[0]["word"], no, why, len(group)))
                if args.dry:
                    continue
                sid = con.execute("INSERT INTO word_senses(word_id, sense_no, pos, meaning) "
                                  "VALUES (?,?,?,?)", (wid, no, "", why)).lastrowid
                created += 1
            if args.dry:
                continue
            for it in group:
                con.execute("UPDATE word_synonyms SET sense_id=? WHERE id=?", (sid, it["id"]))
                moved += 1

    if not args.dry:
        con.commit()
    print("新建义项 %d 个，挪动关系 %d 条" % (created, moved))
    if skipped_multi:
        print("对上好几个中文义、留给人工的 %d 个词：" % len(skipped_multi))
        for w, labels in skipped_multi[:40]:
            print("   %-12s %s" % (w, " / ".join(labels)))
    return 0


if __name__ == "__main__":
    sys.exit(main())