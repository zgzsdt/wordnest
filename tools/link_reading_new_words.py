# -*- coding: utf-8 -*-
"""给这一轮补进词库的 8 个阅读替换词补上词群图近义枝（人工挑的，不用自动环形取邻居）。

背景：`link_reading_syn.py` 是按"组内环形取 4 个"自动连的，对这批词会连出噪音
（`UN -> assembly / tradition / conference`、`favourable -> appropriate / suitable / right`），
所以这 8 个词单独用本脚本，邻居逐个手挑，只挑语义真能互换的：

    center      中心        -> centre / focus / heart / essence
    primarily   主要地      -> main / chief / principal / prime
    strategic   战略的      -> critical / key
    favourable  有利的      -> favorable（英美同词）
    widespread  广泛的      -> general / popular / prevail / prevalent
    trade-off   权衡        -> balance / weigh / assess
    upside      好处        -> advantage / benefit / merit
    regard      认为        -> consider / view / treat / perceive
    meaningful  有意义的    -> significant
    UN          联合国      -> 不连（组内的 assembly / conference 是"会议"，不是"联合国"）

规则沿用 `link_reading_syn.py`：每词 ≤4 条、`(word_id, syn_word)` 已存在就跳过、
义项按中文重叠挑、`kind='synonym'`（图上紫色近义）。可反复跑，第二次全是"跳过"。

用法：
    .venv\\Scripts\\python.exe tools\\link_reading_new_words.py --dry
    .venv\\Scripts\\python.exe tools\\link_reading_new_words.py
"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "words.db"
DRY = "--dry" in sys.argv
MAX_EDGE = 4

# (中心词, 该词在替换表里的中文义项, [邻居...])
EDGES = [
    ("center", "中心（美）", ["centre", "focus", "heart", "essence"]),
    ("primarily", "主要地", ["main", "chief", "principal", "prime"]),
    ("strategic", "战略（性）的", ["critical", "key"]),
    ("favourable", "有利的；认可的", ["favorable"]),
    ("widespread", "广泛的；普遍的", ["general", "popular", "prevail", "prevalent"]),
    ("trade-off", "权衡；取舍", ["balance", "weigh", "assess"]),
    ("upside", "好处；积极的一面", ["advantage", "benefit", "merit"]),
    ("regard", "认为；看待", ["consider", "view", "treat", "perceive"]),
    ("meaningful", "有意义的", ["significant"]),
]


def pick_sense(senses, zh):
    if not senses:
        return None
    if len(senses) == 1:
        return senses[0]
    zh_chars = {ch for ch in zh if ch not in "；;，,、 "}
    best, best_hit = senses[0], -1
    for s in senses:
        hit = len(zh_chars & {ch for ch in (s["meaning"] or "")})
        if hit > best_hit:
            best, best_hit = s, hit
    return best


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row

    added = skipped = 0
    for word, zh, peers in EDGES:
        me = conn.execute("SELECT id, word FROM words WHERE word=? COLLATE NOCASE", (word,)).fetchone()
        if not me:
            print(f"  {word:12s} 词库里没有，跳过")
            continue
        senses = conn.execute(
            "SELECT id, pos, meaning FROM word_senses WHERE word_id=? ORDER BY id", (me["id"],)
        ).fetchall()
        sense = pick_sense(senses, zh)
        if sense is None:
            print(f"  {word:12s} 没有义项，跳过")
            continue

        payload = []
        for peer in peers[:MAX_EDGE]:
            p = conn.execute("SELECT id, word, pos, meaning FROM words WHERE word=? COLLATE NOCASE", (peer,)).fetchone()
            if not p:
                print(f"  {word:12s} 邻居 {peer} 词库里没有，跳过这条")
                continue
            if conn.execute("SELECT 1 FROM word_synonyms WHERE word_id=? AND syn_word=? LIMIT 1",
                            (me["id"], p["word"])).fetchone():
                skipped += 1
                continue
            payload.append((me["id"], sense["meaning"], sense["id"], p["word"],
                            f"{p['pos']} {p['meaning']}".strip(), "synonym"))

        if not payload:
            print(f"  {word:12s} 无需新增")
            continue
        print(f"  {word:12s} -> {', '.join(x[3] for x in payload)}")
        added += len(payload)
        if not DRY:
            conn.executemany(
                "INSERT INTO word_synonyms (word_id, meaning, sense_id, syn_word, syn_meaning, kind) "
                "VALUES (?,?,?,?,?,?)",
                payload,
            )

    if not DRY:
        conn.commit()
    print(f"\n{'[预演] ' if DRY else ''}新增近义边 {added} 条，已存在跳过 {skipped} 条")
    conn.close()


if __name__ == "__main__":
    main()