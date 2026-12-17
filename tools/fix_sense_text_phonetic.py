# -*- coding: utf-8 -*-
"""把纯英文的义项译成中文，并给没有音标的词补音标（朗文查一次，查不到留空）。

修的两类东西：
  · wobble 3 条、append 2 条义项释义是整段英文，图上义项环直接显示英文长句；
  · 67 个词没有音标（points / students 这类复数形式和专有名词），卡片上音标位是空的。

用法：python tools/fix_sense_text_phonetic.py [--dry]
"""
import argparse
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")
sys.path.insert(0, ROOT)

# 义项 id -> (中文释义, 例句中文)
SENSE_FIX = {
    6103: ("摇晃；使晃动", "那堆砖摇晃了几下就倒了。"),
    6104: ("摇摇晃晃地走", "辛迪骑着自行车在街上摇摇晃晃地走。"),
    6105: ("犹豫不定；动摇", "总统在是否出兵的问题上似乎动摇了。"),
    6121: ("附加；增补（写在文末）", "客户调查的结果附在本文件之后。"),
    6122: ("附上；追加（在信后）", "我把你去年寄给我们的信附上了。"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row

    n = 0
    for sid, (meaning, ex_zh) in SENSE_FIX.items():
        row = con.execute("SELECT id, meaning FROM word_senses WHERE id=?", (sid,)).fetchone()
        if not row:
            print("× 义项 %d 不存在" % sid)
            continue
        print("  义项 %d: %s → %s" % (sid, (row["meaning"] or "")[:40], meaning))
        if not args.dry:
            con.execute("UPDATE word_senses SET meaning=?, example_zh=? WHERE id=?",
                        (meaning, ex_zh, sid))
        n += 1
    if not args.dry:
        con.commit()
    print("译了 %d 条义项" % n)

    blank = con.execute("SELECT id, word FROM words WHERE TRIM(COALESCE(phonetic,''))='' "
                        "ORDER BY word").fetchall()
    print("\n没有音标的词 %d 个，开始查朗文" % len(blank))
    if args.dry:
        return 0

    import ldoce
    ok, fail = 0, []
    for r in blank:
        w = r["word"]
        if " " in w:
            fail.append(w)
            continue
        try:
            res = ldoce.lookup(w, timeout=6)
        except Exception:
            res = None
        phon = ((res or {}).get("phon") or "").strip()
        if phon:
            con.execute("UPDATE words SET phonetic=? WHERE id=?", (phon, r["id"]))
            ok += 1
        else:
            fail.append(w)
    con.commit()
    print("补上音标 %d 个，查不到 %d 个" % (ok, len(fail)))
    print("  查不到：", ", ".join(fail[:40]))
    return 0


if __name__ == "__main__":
    sys.exit(main())