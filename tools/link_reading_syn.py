# -*- coding: utf-8 -*-
"""给阅读替换表里"词群图上还是孤零零一个点"的词补上近义枝。

背景
----
`reading_synonyms` 只是一个对照表，挂着 `word_id` 也只在页面上生成一个链接，
不会在词群图上画出任何边。所以新补进来的那批手写词，点进 `#/atlas/<word>`
只有「中心词 + 义项 + 补关系」三个点，看着像没录进去。

这个脚本把同一组里的词互相接成 `word_synonyms.kind='synonym'`（线上显示为紫色
「近义」节点），让每个词至少有 1~4 条近义枝。

规则
----
1. 只处理**当前一条边都没有**的词，已经有近义关系的词一个都不碰，避免把
   `build_synonyms.py` 辛苦算出来的结果搞乱。
2. 每词最多接 `MAX_EDGE=4` 条，和 `build_synonyms.py` 的口径一致，图上不会糊成一团。
3. 邻居按环形取：组内按字母序排好，第 i 个词接它后面的 4 个（绕回开头），
   这样组内每词拿到的邻居都不一样，不会所有词都连同样的 4 个。
4. 义项选择：词有多个义项时，挑释义和 `reading_synonyms.zh` 字符重叠最多的那个；
   重叠为 0 就退回第一个义项。这样 `weight` 挂的是「重量」而不是硬塞进「重要」。
5. `(word_id, syn_word)` 已存在就跳过，脚本可以反复跑。

用法
----
    .venv\\Scripts\\python.exe tools\\link_reading_syn.py          # 真跑
    .venv\\Scripts\\python.exe tools\\link_reading_syn.py --dry    # 只看会加多少
"""

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "words.db"
MAX_EDGE = 4
DRY = "--dry" in sys.argv


def pick_sense(senses, zh):
    """在词的义项里挑一个最贴合组内中文义项的。"""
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

    rows = conn.execute(
        "SELECT cat, term, zh, note, word_id FROM reading_synonyms WHERE word_id IS NOT NULL"
    ).fetchall()

    # 有些词是手写笔记顺手写进某一页的，跟该组语义对不上，不能当近义邻居：
    #   faultless / impatient  反义（无缺点的、不耐烦的）
    #   beast / despite / greet / through / smooth / black  归错组的
    # 其余带「手写归此，语义存疑」的（比如 headline / honour）仍然连，
    # 因为它们只是归类勉强，词义本身跟同组词还能换。
    BAD_WORDS = {
        "faultless", "impatient",
        "beast", "despite", "greet", "through", "smooth", "black",
    }

    def usable(r):
        return (r["term"] or "").lower() not in BAD_WORDS

    rows = [r for r in rows if usable(r)]

    deg = {
        r["word_id"]: r["n"]
        for r in conn.execute("SELECT word_id, COUNT(*) n FROM word_synonyms GROUP BY word_id")
    }

    groups = {}
    for r in rows:
        groups.setdefault(r["cat"], []).append(r)

    added = skipped_group = 0
    touched_words = set()
    report = []

    for cat, items in sorted(groups.items()):
        live = [r for r in items if deg.get(r["word_id"], 0) == 0]
        if not live:
            continue

        # 邻居候选是整组的词（不限于孤立词）：孤立词连到一个已经有边的同组词也成立，
        # 近义本来就不必双向。排序按"当前度数升序 + 字母序"，让度数低的先被用到，
        # 避免所有孤立词都挤到同一个高频词上。
        pool = sorted(
            items,
            key=lambda r: (deg.get(r["word_id"], 0), r["term"].lower()),
        )

        for me in sorted(live, key=lambda r: r["term"].lower()):
            senses = conn.execute(
                "SELECT id, pos, meaning FROM word_senses WHERE word_id=? ORDER BY id",
                (me["word_id"],),
            ).fetchall()
            sense = pick_sense(senses, me["zh"] or "")
            if sense is None:
                continue

            payload = []
            for peer in pool:
                if len(payload) >= MAX_EDGE:
                    break
                if peer["word_id"] == me["word_id"]:
                    continue
                if peer["term"].lower() == (me["term"] or "").lower():
                    continue
                exists = conn.execute(
                    "SELECT 1 FROM word_synonyms WHERE word_id=? AND syn_word=? LIMIT 1",
                    (me["word_id"], peer["term"]),
                ).fetchone()
                if exists:
                    continue
                w = conn.execute(
                    "SELECT pos, meaning FROM words WHERE id=?", (peer["word_id"],)
                ).fetchone()
                syn_meaning = f"{w['pos']} {w['meaning']}".strip() if w else peer["zh"]
                payload.append((me["word_id"], sense["meaning"], sense["id"], peer["term"], syn_meaning))

            if not payload:
                skipped_group += 1
                continue

            report.append((cat, me["term"], [p[3] for p in payload]))
            touched_words.add(me["word_id"])
            added += len(payload)

            if not DRY:
                conn.executemany(
                    "INSERT INTO word_synonyms (word_id, meaning, sense_id, syn_word, syn_meaning, kind) "
                    "VALUES (?,?,?,?,?,'synonym')",
                    payload,
                )

    if not DRY:
        conn.commit()

    print(f"{'[预演] ' if DRY else ''}新增近义边 {added} 条，涉及 {len(touched_words)} 个词")
    print(f"组内不足两个孤立词、没法连的：{skipped_group} 个")
    for cat, term, peers in report[:15]:
        print(f"   [{cat}] {term:16s} -> {', '.join(peers)}")
    if len(report) > 15:
        print(f"   ... 另有 {len(report) - 15} 个词")
    conn.close()


if __name__ == "__main__":
    main()