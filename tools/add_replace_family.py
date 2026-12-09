# -*- coding: utf-8 -*-
"""补「阅读同义替换」与「同类词」两类关系。

用户的原话：不要只收严格同义词，表达相关、阅读里会被替换的说法也要连上，
但要在图上标清楚是哪一种。于是 word_synonyms.kind 分三档：

  synonym  严格同义，句子互换不改意（默认值，已有数据都是这档）
  replace  阅读里的同义替换：school ↔ university，句子能换，但严格说有区别
  category 同类词，同一语义场：year / month / day / season，不能互换但该一起记

本脚本先落两族：
  · 学校：school / university / college / academy / institute（replace）
          + campus / faculty / department / education（category）
  · 时间：year / month / week / day / hour / minute / time / date / period /
          era / century / decade / season / age / moment / morning / afternoon /
          evening / night（category）

每对关系双向各写一行，图上两个词互相都能走到。

用法：
  python tools/add_replace_family.py --dry
  python tools/add_replace_family.py
"""
import argparse
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = os.path.join(ROOT, "words.db")

# kind → {词: [关联词]}
FAMILIES = {
    "replace": {
        # 阅读里 "at school" 常被 "at university / college" 替换，学院类还能换 academy / institute
        "school": ["university", "college", "academy", "institute"],
        "university": ["school", "college", "academy", "institute"],
        "college": ["university", "school", "academy", "institute"],
        "academy": ["institute", "college", "school"],
        "institute": ["academy", "college", "school"],
    },
    "category": {
        # 学校这一摊不能互换但会一起出现：校园、院系、系、教育
        "school": ["campus", "faculty", "department", "education"],
        "university": ["campus", "faculty", "department"],
        "college": ["campus", "faculty", "department"],
        # 时间：以年/月/日/时为骨架，两边挂"时期"和"一天里的时段"
        "year": ["month", "day", "decade", "century", "period", "season", "time"],
        "month": ["week", "year", "day", "season", "date"],
        "week": ["day", "month", "year", "date"],
        "day": ["week", "month", "year", "date", "morning", "night", "time"],
        "hour": ["minute", "day", "time"],
        "minute": ["hour", "moment", "time"],
        "time": ["period", "moment", "era", "date", "age", "year"],
        "date": ["day", "time", "month", "year"],
        "period": ["time", "era", "term", "century", "decade", "year"],
        "era": ["period", "age", "century", "decade"],
        "century": ["decade", "era", "period", "year"],
        "decade": ["century", "era", "period", "year"],
        "season": ["year", "month", "period"],
        "age": ["era", "period", "year", "time"],
        "moment": ["time", "minute", "period"],
        "morning": ["afternoon", "evening", "night", "day"],
        "afternoon": ["morning", "evening", "night"],
        "evening": ["afternoon", "night", "morning"],
        "night": ["evening", "morning", "day", "afternoon"],
    },
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA journal_mode=WAL")
    if "kind" not in {r[1] for r in conn.execute("PRAGMA table_info(word_synonyms)")}:
        conn.execute("ALTER TABLE word_synonyms ADD COLUMN kind TEXT DEFAULT 'synonym'")
        conn.commit()
    conn.execute("UPDATE word_synonyms SET kind='synonym' WHERE COALESCE(kind,'')=''")
    conn.commit()

    info, sense_of = {}, {}
    for wid, word, meaning in conn.execute("SELECT id, word, meaning FROM words"):
        info[word.lower()] = (wid, meaning or "")
    for sid, wid in conn.execute("SELECT id, word_id FROM word_senses ORDER BY sense_no"):
        sense_of.setdefault(wid, []).append(sid)
    existing = {}
    for rid, wid, sid, syn in conn.execute(
            "SELECT id, word_id, sense_id, syn_word FROM word_synonyms"):
        existing[(wid, sid, (syn or "").lower())] = rid

    add_rows, skip, relabel, missing = [], 0, [], set()
    for kind, pairs in FAMILIES.items():
        for src, targets in pairs.items():
            for a, b in [(src, t) for t in targets] + [(t, src) for t in targets]:
                if a not in info:
                    missing.add(a)
                    continue
                if b not in info:
                    missing.add(b)
                    continue
                wid, _ = info[a]
                sids = sense_of.get(wid) or []
                if not sids:
                    continue
                sid = sids[0]
                key = (wid, sid, b)
                if key in existing:
                    # 之前被朗文那轮当成了严格同义，这里改成本族的类型，免得同一对关系两种口径
                    skip += 1
                    relabel.append((kind, existing[key]))
                    continue
                existing[key] = None
                add_rows.append((wid, b, info[b][1], sid, kind))

    print(f"新增 {len(add_rows)} 条，已存在 {skip} 条"
          + (f"，词库缺失 {sorted(missing)}" if missing else ""))
    from collections import Counter
    print("按类型：", dict(Counter(r[4] for r in add_rows)))
    for r in add_rows[:10]:
        src = conn.execute("SELECT word FROM words WHERE id=?", (r[0],)).fetchone()[0]
        print(f"   [{r[4]:8s}] {src:12s} → {r[1]:12s}（{r[2][:12]}）")

    if args.dry:
        print("\n--dry：未写入")
        conn.close()
        return
    conn.executemany(
        "UPDATE word_synonyms SET kind=? WHERE id=?",
        [(k, rid) for k, rid in relabel if rid])
    conn.executemany(
        "INSERT INTO word_synonyms (word_id, syn_word, syn_meaning, sense_id, meaning, kind)"
        " VALUES (?,?,?,?,?,?)",
        [(r[0], r[1], r[2], r[3],
          conn.execute("SELECT meaning FROM word_senses WHERE id=?", (r[3],)).fetchone()[0], r[4])
         for r in add_rows])
    conn.commit()
    print("\n完成，近义总数",
          conn.execute("SELECT COUNT(*) FROM word_synonyms").fetchone()[0])
    for kind, n in conn.execute(
            "SELECT kind, COUNT(*) FROM word_synonyms GROUP BY kind ORDER BY 2 DESC"):
        print(f"   {kind:9s}{n}")
    conn.close()


if __name__ == "__main__":
    main()