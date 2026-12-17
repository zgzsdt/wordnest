# -*- coding: utf-8 -*-
"""音标收口：一个词只留第一套读音，词组按单词音标重新拼。

起因：netem2024 那批词音标写成了 `/ðə/; /ði/; /ðiː/` 这种多读音形式，单词行看着乱，
词组（the box、a lot）拼出来的更是 `/ðə/; /ði/; /ðiː bɒks/` 这种断开的碎片。

用法：python tools/normalize_phonetic.py [--dry]
"""
import argparse
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")


def first(ph):
    """取第一段读音，统一成 /.../。"""
    p = (ph or "").strip()
    if not p:
        return ""
    p = re.split(r"\s*[;；]\s*", p)[0]
    p = p.strip().strip("/").strip()
    if not p:
        return ""
    return "/" + p + "/"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row

    rows = con.execute("SELECT id, word, phonetic, source FROM words "
                       "WHERE phonetic LIKE '%;%' AND source<>'phrase'").fetchall()
    print("单词里多读音的 %d 个" % len(rows))
    for r in rows[:6]:
        print("   %-10s %-40s → %s" % (r["word"], r["phonetic"], first(r["phonetic"])))
    if not args.dry:
        for r in rows:
            con.execute("UPDATE words SET phonetic=? WHERE id=?", (first(r["phonetic"]), r["id"]))
        con.commit()

    # 词组音标按单词重拼
    phrases = con.execute("SELECT id, word FROM words WHERE source='phrase'").fetchall()
    fixed = miss = 0
    for p in phrases:
        parts = []
        for tk in re.findall(r"[A-Za-z][A-Za-z'\-]*", p["word"]):
            row = con.execute("SELECT phonetic FROM words WHERE word=? COLLATE NOCASE LIMIT 1",
                              (tk,)).fetchone()
            ph = first(row["phonetic"]) if row else ""
            ph = ph.strip("/").strip()
            if not ph:
                parts = None
                break
            parts.append(ph)
        if not parts:
            miss += 1
            continue
        v = "/" + " ".join(parts) + "/"
        if not args.dry:
            con.execute("UPDATE words SET phonetic=? WHERE id=?", (v, p["id"]))
        fixed += 1
    if not args.dry:
        con.commit()
    print("词组重拼 %d 个，仍有单词缺音标的 %d 个" % (fixed, miss))

    if not args.dry:
        bad = con.execute("SELECT COUNT(*) FROM words WHERE phonetic LIKE '%;%'").fetchone()[0]
        empty = con.execute("SELECT COUNT(*) FROM words WHERE TRIM(COALESCE(phonetic,''))=''").fetchone()[0]
        print("带分号残留 %d 个，空音标 %d 个" % (bad, empty))
    return 0


if __name__ == "__main__":
    sys.exit(main())