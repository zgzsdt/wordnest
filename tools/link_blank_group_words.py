# -*- coding: utf-8 -*-
"""把阅读替换里「一个词自成一组、图上什么都没有」的词接上确定无疑的近义。

只接语义对得上的三对，剩下的（smooth / UN / impatient / must）没有可靠的伙伴，不硬凑：
  well（adv. 很；相当）  ↔ quite（相当的）
  congress（国会）        ↔ parliament（议会；国会）
  greet（问候；打招呼）   ↔ welcome（欢迎）

顺手改一个明显的错：parliament 的释义写成了「原谅、国会」（pardon 串行了），改成「议会；国会」。

用法：python tools/link_blank_group_words.py [--dry]
"""
import argparse
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")

PAIRS = [
    # (词, 给这个词补的义项, 对方词, 给对方补的义项, 这一对的中文义)
    ("well", "很；相当（adv.）", "quite", "相当的", "很；相当"),
    ("congress", "国会；代表大会", "parliament", "议会；国会", "国会；议会"),
    ("greet", "问候；打招呼", "welcome", "欢迎", "问候；欢迎"),
]


def wid(con, w):
    r = con.execute("SELECT id FROM words WHERE word=?", (w,)).fetchone()
    return r[0] if r else None


def ensure_sense(con, word_id, meaning, dry):
    r = con.execute("SELECT id FROM word_senses WHERE word_id=? AND TRIM(meaning)=?",
                    (word_id, meaning)).fetchone()
    if r:
        return r[0]
    no = con.execute("SELECT COALESCE(MAX(sense_no),0)+1 FROM word_senses WHERE word_id=?",
                     (word_id,)).fetchone()[0]
    print("    补义项 %d「%s」" % (no, meaning))
    if dry:
        return None
    return con.execute("INSERT INTO word_senses(word_id, sense_no, pos, meaning) VALUES (?,?,?,?)",
                       (word_id, no, "", meaning)).lastrowid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    con = sqlite3.connect(DB)

    # parliament 的释义纠错
    pid = wid(con, "parliament")
    if pid:
        for sid, txt in con.execute("SELECT id, meaning FROM word_senses WHERE word_id=?", (pid,)).fetchall():
            if "原谅" in (txt or ""):
                print("parliament 义项 %d：「%s」→「议会；国会」" % (sid, txt))
                if not args.dry:
                    con.execute("UPDATE word_senses SET meaning=? WHERE id=?", ("议会；国会", sid))
                w = con.execute("SELECT id, meaning FROM words WHERE id=?", (pid,)).fetchone()
                if w and "原谅" in (w[1] or ""):
                    if not args.dry:
                        con.execute("UPDATE words SET meaning=? WHERE id=?", ("议会；国会", pid))

    added = 0
    for a, am, b, bm, zh in PAIRS:
        ia, ib = wid(con, a), wid(con, b)
        if not ia or not ib:
            print("跳过 %s ↔ %s（库里缺词）" % (a, b))
            continue
        print("%s ↔ %s（%s）" % (a, b, zh))
        sa = ensure_sense(con, ia, am, args.dry)
        sb = ensure_sense(con, ib, bm, args.dry)
        if args.dry:
            continue
        for me, other, oid, sm, sid in ((ia, b, sb, zh, sa), (ib, a, sa, zh, sb)):
            ex = con.execute("SELECT id FROM word_synonyms WHERE word_id=? AND syn_word=? AND sense_id=?",
                             (me, other, sid)).fetchone()
            if ex:
                continue
            con.execute("INSERT INTO word_synonyms(word_id, meaning, syn_word, syn_meaning, sense_id, kind) "
                        "VALUES (?,?,?,?,?, 'synonym')", (me, sm, other, sm, sid))
            added += 1
    if not args.dry:
        con.commit()
    print("新增近义 %d 条" % added)
    return 0


if __name__ == "__main__":
    sys.exit(main())