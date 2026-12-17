# -*- coding: utf-8 -*-
"""按「义项中文释义」给全库补近义。

背景：fashion 的手动加了义项②「制定」，图上这一支是空的 —— 库里 9,265 条近义
都是从朗文 THESAURUS 按英文词条抓下来的，只覆盖了当年抓到的那个义项，后来补的
义项没人管。近义表里也没有一条 syn_meaning 写「制定」，按字面查是查不到的。

做法：data/zh_syn_clusters.json 把同一个意思的几种中文说法编成一组（制定 / 制订 /
拟定 / 规划 / 起草 / 规定 / 确立…），两条例项的释义只要落在同一组，就判为近义。
这样 fashion「制定」能连上 formulate「规划、制订」、draft「草稿、起草」、
regulation「规定」，而这些词在字面上跟 fashion 差得很远。

用法：
  python tools/build_sense_syn.py --dry            # 只看会补哪些，不写库
  python tools/build_sense_syn.py --only-empty     # 只补「有义项、但这一支空着」的
  python tools/build_sense_syn.py --write          # 写库（先备份）
"""
import argparse
import os
import shutil
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")
sys.path.insert(0, ROOT)
import zh_syn   # 切词 / 簇表 / 变形判断都跟 /api/sense-suggest 共用一份

MAX_PER_SENSE = 6          # 一个义项最多补这么多条，多了图上画不下


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--only-empty", action="store_true",
                    help="只处理「这一支没有任何近义」的义项")
    ap.add_argument("--limit", type=int, default=0, help="调试用：只看前 N 条")
    args = ap.parse_args()

    clusters, term2groups = zh_syn.reload()
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    senses = [dict(r) for r in cur.execute(
        "SELECT s.id, s.word_id, s.sense_no, s.meaning, w.word FROM word_senses s "
        "JOIN words w ON w.id=s.word_id ORDER BY s.word_id, s.sense_no")]
    print(f"义项 {len(senses)} 条，语义簇 {len(clusters)} 组")

    # 每个义项：属于哪些簇 + 该义项已有的近义
    for s in senses:
        s["groups"] = set()
        for p in zh_syn.phrases(s["meaning"]):
            s["groups"] |= term2groups.get(p, set())
    have_syn = {}
    for r in cur.execute("SELECT sense_id, COUNT(*) c FROM word_synonyms WHERE sense_id IS NOT NULL GROUP BY sense_id"):
        have_syn[r["sense_id"]] = r["c"]
    for s in senses:
        s["has"] = have_syn.get(s["id"], 0)

    by_group = {}
    for s in senses:
        for g in s["groups"]:
            by_group.setdefault(g, []).append(s)

    all_words = {r["word"].lower() for r in cur.execute("SELECT word FROM words")}
    is_inflection = zh_syn.is_inflection

    plans = []
    for s in senses:
        if args.only_empty and s["has"]:
            continue
        if not s["groups"]:
            continue
        # 变形词条本身（questions / jobs）不补，它不是独立单词
        if is_inflection(s["word"], all_words):
            continue
        mates, seen = [], set()
        for g in s["groups"]:
            for o in by_group[g]:
                if o["word_id"] == s["word_id"] or o["id"] == s["id"]:
                    continue
                key = (o["word"].lower(), o["word_id"])
                if key in seen:
                    continue
                seen.add(key)
                mates.append((o, g))
        if not mates:
            continue
        # 已有的近义不重复加
        exist = {r["syn_word"].lower() for r in cur.execute(
            "SELECT syn_word FROM word_synonyms WHERE sense_id=?", (s["id"],))}
        exist |= {r["syn_word"].lower() for r in cur.execute(
            "SELECT syn_word FROM word_synonyms WHERE word_id=?", (s["word_id"],))}
        picked, seenw = [], set()
        for o, g in mates:
            wl = o["word"].lower()
            if wl in exist or wl in seenw or is_inflection(o["word"], all_words):
                continue
            seenw.add(wl)
            picked.append(o)
            if len(picked) >= MAX_PER_SENSE:
                break
        if picked:
            plans.append((s, picked))

    print(f"计划补 {sum(len(p) for _, p in plans)} 条，涉及 {len(plans)} 个义项")
    if args.limit:
        plans = plans[:args.limit]
    for s, picked in plans:
        print(f'  {s["word"]:14} 义{s["sense_no"]} {s["meaning"][:16]:18} -> '
              + " / ".join(f'{o["word"]}({o["meaning"][:10]})' for o in picked))

    if args.dry or not args.write:
        print("dry-run，未写库")
        return 0

    bak = DB + ".before-sensesyn.bak"
    if not os.path.exists(bak):
        shutil.copyfile(DB, bak)
        print(f"已备份 {os.path.basename(bak)}")

    n = 0
    for s, picked in plans:
        for ordn, o in enumerate(picked):
            cur.execute(
                "INSERT INTO word_synonyms(word_id, meaning, syn_word, syn_meaning, sense_id, kind) "
                "VALUES (?,?,?,?,?,?)",
                (s["word_id"], s["meaning"], o["word"], o["meaning"], s["id"], "synonym"))
            n += 1
    con.commit()
    print(f"写入 {n} 条")
    print("近义总数", cur.execute("SELECT COUNT(*) FROM word_synonyms").fetchone()[0])
    left = cur.execute("""SELECT COUNT(*) FROM word_senses s WHERE NOT EXISTS
        (SELECT 1 FROM word_synonyms y WHERE y.sense_id=s.id)""").fetchone()[0]
    print("仍空着的义项", left)
    print("外键检查", "OK" if not cur.execute("PRAGMA foreign_key_check").fetchall() else "有错")
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())