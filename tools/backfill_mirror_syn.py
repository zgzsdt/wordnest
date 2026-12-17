# -*- coding: utf-8 -*-
"""把「一边有、另一边没有」的近义关系补成双向。

`word_synonyms` 里的方向是「谁写的算谁」：在 ability 上写了 capability，
capability 的页面上只有靠 inbound 查出来的「反向近义」（粉色）。这类单向行
全库有 1,891 条，看着就像"加了一边另一边没加"。这个脚本给每条单向行补一条
反向行（挂到对方的第一个义项上），补完之后任何一个词的关系在对面都能点到。

幂等：已经成对的不动，重复跑不会插重。对面那个词不在词库里（纯字符串）的跳过。

用法：
    python tools/backfill_mirror_syn.py --dry     # 只看要补多少条
    python tools/backfill_mirror_syn.py           # 真写库
"""
import argparse
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="只统计，不写库")
    args = ap.parse_args()

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT s.id, s.word_id, s.sense_id, s.meaning, s.syn_word, s.syn_meaning, "
        "       COALESCE(s.kind,'synonym') AS kind, w.word AS src_word "
        "FROM word_synonyms s JOIN words w ON w.id=s.word_id").fetchall()
    have = set((r["src_word"].lower(), (r["syn_word"] or "").lower(), r["kind"]) for r in rows)

    todo, skipped = [], 0
    # 早先批量导入时把 make 的 -ing 形式当成了「形成/制作」的同义词，形成 8 条脏边
    # （encourage → making、element → making …）。这批先不动，等人工确认后再处理，
    # 免得把「making」整页塞满不相干的词。
    HOLD = {"making"}
    for r in rows:
        a, b, kind = r["src_word"], (r["syn_word"] or "").strip(), r["kind"]
        if not b:
            continue
        if b.lower() in HOLD:
            continue
        if (b.lower(), a.lower(), kind) in have:
            continue
        tgt = con.execute("SELECT id, word, meaning FROM words WHERE word=? COLLATE NOCASE "
                          "LIMIT 1", (b,)).fetchone()
        if not tgt:
            skipped += 1
            continue
        todo.append((r, tgt))
        have.add((b.lower(), a.lower(), kind))     # 同批里互相指向的只补一次

    print(f"单向关系 {len(todo)} 条要补，对面不在词库的 {skipped} 条跳过")
    if args.dry:
        for r, tgt in todo[:10]:
            print(f"  {r['src_word']} → {r['syn_word']}  ⇒ 补 {tgt['word']} → {r['src_word']}")
        return 0

    def best_sense(tgt, src_meaning):
        """在对方义项里挑释义和本义项最像的那条（按汉字重合数），避免挂到不相干的义项。"""
        cand = con.execute("SELECT id, meaning FROM word_senses WHERE word_id=? "
                           "ORDER BY sense_no, id", (tgt["id"],)).fetchall()
        if not cand:
            return None
        base = set(ch for ch in (src_meaning or "") if "\u4e00" <= ch <= "\u9fa5")
        best, best_n = cand[0], -1
        for s in cand:
            m = set(ch for ch in (s["meaning"] or "") if "\u4e00" <= ch <= "\u9fa5")
            k = len(base & m)
            if k > best_n:
                best, best_n = s, k
        return best

    n = 0
    for r, tgt in todo:
        s = best_sense(tgt, r["meaning"] or r["syn_meaning"])
        con.execute(
            "INSERT INTO word_synonyms(word_id, sense_id, meaning, syn_word, syn_meaning, kind) "
            "VALUES (?,?,?,?,?,?)",
            (tgt["id"], s["id"] if s else None,
             ((s["meaning"] if s else "") or (tgt["meaning"] or "")).strip(),
             r["src_word"], (r["meaning"] or r["syn_meaning"] or "").strip(), r["kind"]))
        n += 1
    con.commit()

    left = con.execute(
        "SELECT COUNT(*) FROM word_synonyms s JOIN words w ON w.id=s.word_id").fetchone()[0]
    print(f"补了 {n} 条反向关系，word_synonyms 现在 {left} 行")
    return 0


if __name__ == "__main__":
    sys.exit(main())