# -*- coding: utf-8 -*-
"""阅读替换同组内全部互相连上（不再要求汉字重合 ≥2）。

理由：这张表的 cat 就是「同一个中文义」，同组的词/说法本来就该互相当替换。
上一版怕误连（adhere ↔ support 只因共用「持」），用汉字重合 ≥2 卡了一道，
结果是 a great deal of、give way 这种组内只剩自己一条的人还挂不上。
同一组按定义就是同义，直接全连。

用法：python tools/link_reading_cat_all.py [--dry]
"""
import argparse
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row

    groups = {}
    for r in con.execute("SELECT id, cat, term, zh, word_id FROM reading_synonyms "
                         "WHERE word_id IS NOT NULL"):
        groups.setdefault(r["cat"], []).append(r)

    add = 0
    touched = set()
    for cat, rows in groups.items():
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                a, b = rows[i], rows[j]
                if a["word_id"] == b["word_id"]:
                    continue
                for me, other in ((a, b), (b, a)):
                    ex = con.execute(
                        "SELECT 1 FROM word_synonyms WHERE word_id=? AND lower(syn_word)=lower(?) "
                        "AND COALESCE(kind,'synonym')='replace'",
                        (me["word_id"], other["term"])).fetchone()
                    if ex:
                        continue
                    if args.dry:
                        add += 1
                        touched.add(cat)
                        continue
                    sid = con.execute("SELECT id FROM word_senses WHERE word_id=? "
                                      "ORDER BY sense_no LIMIT 1", (me["word_id"],)).fetchone()["id"]
                    con.execute("INSERT INTO word_synonyms(word_id, meaning, syn_word, syn_meaning, "
                                "sense_id, kind) VALUES (?,?,?,?,?, 'replace')",
                                (me["word_id"], me["zh"], other["term"], other["zh"], sid))
                    add += 1
                    touched.add(cat)
    if not args.dry:
        con.commit()
    print("补 replace 边 %d 条，涉及 %d 组" % (add, len(touched)))
    if not args.dry:
        n = con.execute("SELECT COUNT(*) FROM word_synonyms WHERE kind='replace'").fetchone()[0]
        print("replace 边总数 %d，近义总数 %d" % (
            n, con.execute("SELECT COUNT(*) FROM word_synonyms").fetchone()[0]))
    return 0


if __name__ == "__main__":
    sys.exit(main())