# -*- coding: utf-8 -*-
"""把「爱 / 珍惜」这一族的词手工连成一片。

起因：在单词本里搜「爱」出来的 13 个词，点进去有一半是空的——
beloved、cherish、favorite、preference、amateur 的图上只有一个义项节点，
没有近义可点。朗文对这些词要么没有 THESAURUS 板块，要么给的组对不上，
自动抓取补不到，只能人工把这一族理一遍。

原则：只连真近义，不硬凑同主题。
  · adore / affection / love          —— 热爱
  · beloved / dear / darling / favorite —— 心爱的
  · cherish / treasure / value / prize  —— 珍视
  · preference / choice               —— 偏爱、选择
  · amateur / layman                  —— 业余、门外汉
  · patriotic / loyal                 —— 爱国、忠诚
  · lovely / taking / beautiful       —— 迷人的（本来就有，脚本跳过）

同时删掉 dear「亲爱的」下面挂着的 expensive —— 那是 dear 的另一个义项（贵），
挂错地方了。

用法：
  python tools/add_love_family.py --dry
  python tools/add_love_family.py
"""
import argparse
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = os.path.join(ROOT, "words.db")

# 词 → 它的近义（两个方向都写，图才能互相走过去）
PAIRS = {
    "beloved": ["dear", "darling", "precious", "favorite"],
    "cherish": ["treasure", "value", "prize", "adore"],
    "favorite": ["beloved", "precious", "dear"],
    "preference": ["choice"],
    "amateur": ["layman"],
    "dear": ["beloved", "precious"],
    "darling": ["beloved"],
    "patriotic": ["loyal"],
    "treasure": ["cherish"],
    "value": ["cherish"],
    "prize": ["cherish"],
    "precious": ["beloved"],
    "layman": ["amateur"],
    "choice": ["preference"],
    "loyal": ["patriotic"],
}

# 挂错义项的边：dear 的"亲爱的"下不该出现 expensive
DROP = [("dear", "expensive")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA journal_mode=WAL")

    info = {}
    for wid, word, meaning in conn.execute("SELECT id, word, meaning FROM words"):
        info[word.lower()] = (wid, meaning or "")
    sense_of = {}
    for sid, wid in conn.execute("SELECT id, word_id FROM word_senses ORDER BY sense_no"):
        sense_of.setdefault(wid, []).append(sid)
    existing = {(wid, sid, (syn or "").lower())
                for wid, sid, syn in
                conn.execute("SELECT word_id, sense_id, syn_word FROM word_synonyms")}

    add_rows, skip = [], 0
    for src, targets in PAIRS.items():
        if src not in info:
            print(f"  跳过 {src}：不在词库")
            continue
        wid, src_meaning = info[src]
        sids = sense_of.get(wid) or []
        if not sids:
            print(f"  跳过 {src}：没有义项")
            continue
        sid = sids[0]  # 这一族的词都是单义项；多义项时取第一条（最常用）
        sense_meaning = conn.execute(
            "SELECT meaning FROM word_senses WHERE id=?", (sid,)).fetchone()[0] or src_meaning
        for t in targets:
            if t not in info:
                print(f"  跳过 {src} → {t}：目标不在词库")
                continue
            if (wid, sid, t.lower()) in existing:
                skip += 1
                continue
            add_rows.append((wid, sense_meaning, t, info[t][1], sid))

    print(f"新增 {len(add_rows)} 条，已存在跳过 {skip} 条")
    for r in add_rows[:20]:
        src = conn.execute("SELECT word FROM words WHERE id=?", (r[0],)).fetchone()[0]
        print(f"   {src:12s} → {r[2]:12s}（{r[3][:12]}）")

    if args.dry:
        print("\n--dry：未写入")
        conn.close()
        return

    conn.executemany(
        "INSERT INTO word_synonyms (word_id, meaning, syn_word, syn_meaning, sense_id)"
        " VALUES (?,?,?,?,?)", add_rows)
    for word, syn in DROP:
        cur = conn.execute(
            "DELETE FROM word_synonyms WHERE syn_word=? AND word_id="
            "(SELECT id FROM words WHERE word=?)", (syn, word))
        print(f"删除 {word} → {syn}：{cur.rowcount} 条")
    conn.commit()

    total = conn.execute("SELECT COUNT(*) FROM word_synonyms").fetchone()[0]
    cover = conn.execute("""SELECT COUNT(DISTINCT se.word_id) FROM word_synonyms s
        JOIN word_senses se ON se.id=s.sense_id""").fetchone()[0]
    print(f"\n完成：近义 {total} 条，覆盖 {cover} 词")
    conn.close()


if __name__ == "__main__":
    main()