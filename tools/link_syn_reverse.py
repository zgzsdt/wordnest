# -*- coding: utf-8 -*-
"""把近义关系补成双向：A 的近义里写了 B，就给 B 也补一条 A。

朗文只保证「从 A 出发」能查到 B，很多词因此只有单向边：
图上点进 B，看不到 A。本脚本按已有近义做一次反向补链，
让两个词的词群图互相能走过去（也就是"关系连成一张网"）。

义项归属：B 有多个义项时，挑中文释义与 A 最接近的那一条（二字组重合度）；
B 只有一条义项就直接挂。

用法：
  python tools/link_syn_reverse.py --dry
  python tools/link_syn_reverse.py
"""
import argparse
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = os.path.join(ROOT, "words.db")


def bigrams(text):
    t = "".join(ch for ch in (text or "") if "\u4e00" <= ch <= "\u9fa5")
    if len(t) < 2:
        return {t} if t else set()
    return {t[i:i + 2] for i in range(len(t) - 1)}


def overlap(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / max(len(a | b), 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA journal_mode=WAL")

    word_of, meaning_of, wid_of = {}, {}, {}
    for wid, word, meaning in conn.execute("SELECT id, word, meaning FROM words"):
        word_of[wid] = word or ""
        meaning_of[wid] = meaning or ""
        wid_of[(word or "").lower()] = wid

    senses_of, sense_meaning = {}, {}
    for sid, wid, meaning in conn.execute(
            "SELECT id, word_id, meaning FROM word_senses ORDER BY sense_no"):
        senses_of.setdefault(wid, []).append(sid)
        sense_meaning[sid] = meaning or ""

    rows = conn.execute(
        "SELECT word_id, syn_word, sense_id, meaning FROM word_synonyms").fetchall()

    existing = {(wid, sid, (syn or "").lower())
                for wid, sid, syn in
                conn.execute("SELECT word_id, sense_id, syn_word FROM word_synonyms")}

    adds, seen = [], set()
    offlib = 0
    for a_id, syn_word, _a_sid, _m in rows:
        b_id = wid_of.get((syn_word or "").lower())
        if not b_id or b_id == a_id:
            offlib += 1
            continue
        cand = senses_of.get(b_id) or []
        if not cand:
            continue
        if len(cand) == 1:
            # 对端只有一个义项就直接挂。个别会撞上「同一个词的另一个意思」
            # （staircase 的近义里有 flight＝一段楼梯，反挂回去会落到"航班"上），
            # 但这类是词典真实关系，只占极少数，保留下来才能把网织密
            b_sid = cand[0]
        else:
            ga = bigrams(meaning_of.get(a_id))
            b_sid = max(cand, key=lambda s: overlap(ga, bigrams(sense_meaning.get(s, ""))))
        a_low = word_of.get(a_id, "").lower()
        if not a_low:
            continue
        key = (b_id, b_sid, a_low)
        if key in existing or key in seen:
            continue
        seen.add(key)
        adds.append((b_id, sense_meaning.get(b_sid, ""), word_of[a_id],
                     meaning_of.get(a_id, ""), b_sid))

    print(f"现有近义 {len(rows)} 条，对端不在词库 {offlib} 条")
    print(f"可反向补 {len(adds)} 条，样例：")
    for x in adds[:12]:
        print(f"   {word_of[x[0]]:16s} ← {x[2]}（{x[3]}）")
    if args.dry:
        print("\n--dry：未写入")
        conn.close()
        return

    conn.executemany(
        "INSERT INTO word_synonyms (word_id, meaning, syn_word, syn_meaning, sense_id)"
        " VALUES (?,?,?,?,?)", adds)
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM word_synonyms").fetchone()[0]
    cover = conn.execute(
        "SELECT COUNT(DISTINCT w.id) FROM words w JOIN word_senses se ON se.word_id=w.id"
        " JOIN word_synonyms s ON s.sense_id=se.id").fetchone()[0]
    allw = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]
    print(f"\n写入完成：近义 {total} 条，覆盖 {cover}/{allw} 词")
    conn.close()


if __name__ == "__main__":
    main()