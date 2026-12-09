# -*- coding: utf-8 -*-
"""从备份库里把被误删的词（连同义项、词缀关联）搬回主库。

场景：形近组里突然出现 word_id 为空的成员，说明对应的词条被删掉了
（比如在界面上点了「删除此词」）。词删了之后 word_senses / word_affixes
会跟着级联删除，只有 words.db.before-merge.bak 这类备份里还留着原样。

用法：
    python tools/restore_deleted_words.py --dry haul rear reign
    python tools/restore_deleted_words.py haul rear reign
"""
import argparse
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAK = os.path.join(BASE, "words.db.before-merge.bak")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("words", nargs="+", help="要恢复的单词")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(BAK):
        print("找不到备份", BAK)
        return
    bak = sqlite3.connect(BAK)
    bak.row_factory = sqlite3.Row
    db = sqlite3.connect(os.path.join(BASE, "words.db"))
    db.row_factory = sqlite3.Row
    cur = db.cursor()

    for word in args.words:
        row = bak.execute("SELECT * FROM words WHERE lower(word)=?", (word.lower(),)).fetchone()
        if not row:
            print(f"  {word:10s} 备份里没有，跳过")
            continue
        if cur.execute("SELECT 1 FROM words WHERE lower(word)=?", (word.lower(),)).fetchone():
            print(f"  {word:10s} 主库里已经存在，跳过")
            continue
        wid = row["id"]
        taken = cur.execute("SELECT word FROM words WHERE id=?", (wid,)).fetchone()
        if taken:
            print(f"  {word:10s} 原 id {wid} 已被 {taken['word']} 占用，跳过")
            continue
        senses = bak.execute("SELECT * FROM word_senses WHERE word_id=? ORDER BY sense_no, id", (wid,)).fetchall()
        affixes = bak.execute("SELECT * FROM word_affixes WHERE word_id=?", (wid,)).fetchall()
        print(f"  {word:10s} id={wid} 义项 {len(senses)} 词缀 {len(affixes)}")
        if args.dry:
            continue
        cols = row.keys()
        cur.execute(f"INSERT INTO words({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                    tuple(row[c] for c in cols))
        for s in senses:
            keys = [k for k in s.keys() if k != "id"]
            cur.execute(f"INSERT INTO word_senses({','.join(keys)}) VALUES ({','.join('?' * len(keys))})",
                        tuple(s[k] for k in keys))
        for a in affixes:
            keys = [k for k in a.keys() if k != "id"]
            cur.execute(f"INSERT INTO word_affixes({','.join(keys)}) VALUES ({','.join('?' * len(keys))})",
                        tuple(a[k] for k in keys))
        cur.execute("UPDATE similar_words SET word_id=? WHERE lower(word)=? AND word_id IS NULL",
                    (wid, word.lower()))

    if args.dry:
        print("\ndry-run，不写库")
        return
    db.commit()
    print("\n恢复完成。当前：")
    print("  单词", cur.execute("SELECT COUNT(*) FROM words").fetchone()[0],
          "义项", cur.execute("SELECT COUNT(*) FROM word_senses").fetchone()[0],
          "形近成员空外键", cur.execute(
              "SELECT COUNT(*) FROM similar_words WHERE word_id IS NULL OR group_id IS NULL").fetchone()[0])


if __name__ == "__main__":
    main()