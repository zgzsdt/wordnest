# -*- coding: utf-8 -*-
"""把 susceptible / vulnerable / subject 这三个词按「易受…影响、易遭受…」连成一族。

来源是一道考研阅读的改写行：

    are susceptible to emotional changes --- 遭受情感的改变 = be vulnerable to = be subject to

三个词在库里本来各说各的：susceptible 只有「易受感染的」一个义项、vulnerable 只连了
fragile、subject 只有「科目」。这里做四件事（全部幂等，重复跑不会插重）：

  1) 把 susceptible / vulnerable 的第 1 个义项释义补全到「易受…影响」这一层；
  2) 给 subject 补第 2 个义项「易受…影响的；易遭受…的（be subject to）」；
  3) 三个义项两两写成近义（两个方向都写，图上两边都看得到）；
  4) 各自挂一条 be + 形容词 + to 的搭配。

用法：python tools/link_vulnerable_family.py [--dry]
"""
import argparse
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")

POS = "安全、危险与风险"

# 词 -> (义项释义, 例句, 例句中文, 搭配)
SENSE_TEXT = {
    "susceptible": ("易受…影响的；易受感染的", "are susceptible to emotional changes",
                    "易受情感变化的影响", "be susceptible to"),
    "vulnerable": ("易受攻击的、脆弱的", "be vulnerable to emotional changes",
                   "易受情感变化的影响", "be vulnerable to"),
    "subject": ("易受…影响的；易遭受…的（be subject to）", "be subject to emotional changes",
                "易受情感变化的影响", "be subject to"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    sense = {}
    for w, (meaning, ex, ex_zh, phrase) in SENSE_TEXT.items():
        row = con.execute("SELECT id, meaning FROM words WHERE lower(word)=?", (w,)).fetchone()
        if not row:
            print(f"× {w} 不在词库，先补词再跑")
            return 1
        wid = row["id"]
        if w == "subject":
            # subject 原来的第 1 义项是「科目」，这条要单独加一个义项
            s = con.execute("SELECT id FROM word_senses WHERE word_id=? AND meaning LIKE ?",
                            (wid, "%be subject to%")).fetchone()
            if not s:
                no = con.execute("SELECT COALESCE(MAX(sense_no),0)+1 FROM word_senses "
                                 "WHERE word_id=?", (wid,)).fetchone()[0]
                print(f"  subject 加义项 {no}：{meaning}")
                if not args.dry:
                    sid = con.execute(
                        "INSERT INTO word_senses(word_id, sense_no, pos, meaning, example, "
                        "example_zh) VALUES (?,?,?,?,?,?)",
                        (wid, no, POS, meaning, ex, ex_zh)).lastrowid
                    s = {"id": sid}
                else:
                    s = None
            sense[w] = (wid, s["id"] if s else None)
        else:
            s = con.execute("SELECT id FROM word_senses WHERE word_id=? "
                            "ORDER BY sense_no LIMIT 1", (wid,)).fetchone()
            print(f"  {w} 义项 → {meaning}")
            if not args.dry:
                con.execute("UPDATE word_senses SET meaning=?, example=?, example_zh=? WHERE id=?",
                            (meaning, ex, ex_zh, s["id"]))
                con.execute("UPDATE words SET meaning=? WHERE id=?", (meaning, wid))
            sense[w] = (wid, s["id"])

    pairs = [("susceptible", "vulnerable"), ("susceptible", "subject"),
             ("vulnerable", "subject")]
    if not args.dry:
        for a, b in pairs:
            for x, y in ((a, b), (b, a)):
                wid, sid = sense[x]
                twid, tsid = sense[y]
                my_meaning = SENSE_TEXT[x][0]
                other_meaning = SENSE_TEXT[y][0]
                has = con.execute(
                    "SELECT 1 FROM word_synonyms WHERE word_id=? AND lower(syn_word)=lower(?) "
                    "AND sense_id=?", (wid, y, sid)).fetchone()
                if not has:
                    con.execute(
                        "INSERT INTO word_synonyms(word_id, sense_id, meaning, syn_word, "
                        "syn_meaning, kind) VALUES (?,?,?,?,?,'synonym')",
                        (wid, sid, my_meaning, y, other_meaning))
                    print(f"  近义 {x} → {y}")

        for w, (meaning, ex, ex_zh, phrase) in SENSE_TEXT.items():
            wid, sid = sense[w]
            has = con.execute("SELECT 1 FROM word_collocations WHERE word_id=? AND phrase=?",
                              (wid, phrase)).fetchone()
            if not has:
                con.execute(
                    "INSERT INTO word_collocations(word_id, sense_id, phrase, meaning, example, "
                    "example_zh) VALUES (?,?,?,?,?,?)",
                    (wid, sid, phrase, "易受…影响；易遭受…", ex, ex_zh))
                print(f"  搭配 {phrase}")

    if args.dry:
        print("预演完成，未写库")
        return 0
    con.commit()

    for w in SENSE_TEXT:
        wid, sid = sense[w]
        syn = [r["syn_word"] for r in con.execute(
            "SELECT syn_word FROM word_synonyms WHERE word_id=? AND sense_id=?", (wid, sid))]
        print(f"  {w}: 义项 {sid} 近义 {syn}")
    return 0


if __name__ == "__main__":
    sys.exit(main())