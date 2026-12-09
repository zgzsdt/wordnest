# -*- coding: utf-8 -*-
"""把形近词组补密：docx 里的现成分组 + 按编辑距离自动归组。

用法：
    python tools/enrich_similar.py --dry     # 只统计，不写库
    python tools/enrich_similar.py           # 写入 words.db

规则（都是可验证的客观标准，不引入新依赖）：
1. 四六级文档里的表格本身就是一组形近词，直接采信；
2. 自动组：单词长度 >= 4、首字母相同、长度差 <= 1、编辑距离 <= 1（长度 >= 8 放宽到 2），
   组内 2~4 个词；
3. 已经在同一个组里的词不再重复成组；一个词最多进 2 个组，防止关系爆炸。
"""
import argparse
import os
import re
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC_B = r"C:\Users\27916\Desktop\考研\英语\英语资料\大学英语四六级大纲词汇形近易混词（完整版）.docx"


def edit_distance(a, b, cap=3):
    """带提前退出的编辑距离，超过 cap 直接返回 cap+1。"""
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        best = i
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
            best = min(best, cur[j])
        if best > cap:
            return cap + 1
        prev = cur
    return prev[-1]


def read_doc_groups(path):
    """四六级文档：每个表格是一组形近词，第 2 列是单词。"""
    if not os.path.exists(path):
        return []
    from docx import Document
    doc = Document(path)
    out = []
    for tb in doc.tables:
        rows = []
        for r in tb.rows:
            cells = [c.text.strip() for c in r.cells]
            if len(cells) < 2:
                continue
            w = cells[1].strip().lower()
            if re.fullmatch(r"[a-z][a-z\-' ]{1,24}", w):
                rows.append(w)
        rows = list(dict.fromkeys(rows))
        if 2 <= len(rows) <= 6:
            out.append(rows)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    conn = sqlite3.connect(os.path.join(BASE, "words.db"))
    conn.row_factory = sqlite3.Row

    words = {r["word"].lower(): dict(r) for r in
             conn.execute("SELECT id, word, phonetic, meaning FROM words")}
    print("词库单词数", len(words))

    # 现有分组
    groups = {}
    for r in conn.execute("SELECT group_id, lower(word) AS w FROM similar_words "
                          "WHERE group_id IS NOT NULL"):
        groups.setdefault(r["group_id"], set()).add(r["w"])
    existing_pairs = set()
    word_group_count = {}
    for gid, members in groups.items():
        for w in members:
            word_group_count[w] = word_group_count.get(w, 0) + 1
        ms = sorted(members)
        for i in range(len(ms)):
            for j in range(i + 1, len(ms)):
                existing_pairs.add((ms[i], ms[j]))
    print("现有组", len(groups), "成员", sum(len(v) for v in groups.values()))

    # 候选组 1：文档表格
    doc_groups = read_doc_groups(DOC_B)
    print("文档表格组", len(doc_groups))

    # 候选组 2：编辑距离自动归组
    buckets = {}
    for w in words:
        if len(w) < 4 or not w.isalpha():
            continue
        buckets.setdefault((w[0], len(w) // 2), []).append(w)

    auto_groups = []
    for key in sorted(buckets):
        pool = sorted(buckets[key])
        used = set()
        for i, a in enumerate(pool):
            if a in used:
                continue
            mate = []
            for b in pool[i + 1:]:
                if b in used or abs(len(a) - len(b)) > 1:
                    continue
                cap = 2 if max(len(a), len(b)) >= 8 else 1
                if edit_distance(a, b, cap) <= cap:
                    mate.append(b)
                    if len(mate) >= 3:
                        break
            if mate:
                used.add(a)
                used.update(mate)
                auto_groups.append([a] + mate)
    print("自动候选组", len(auto_groups))

    def ok(group):
        """过滤：成员在词库里、没两两已同组、每词最多 2 组。"""
        g = [w for w in dict.fromkeys(group) if w in words]
        if len(g) < 2:
            return None
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                if tuple(sorted((g[i], g[j]))) in existing_pairs:
                    return None
        if any(word_group_count.get(w, 0) >= 2 for w in g):
            return None
        return g[:6]

    picked, seen_sig = [], set()
    for g in doc_groups + auto_groups:
        fine = ok(g)
        if not fine:
            continue
        sig = tuple(sorted(fine))
        if sig in seen_sig:
            continue
        seen_sig.add(sig)
        picked.append(fine)
        for i in range(len(fine)):
            for j in range(i + 1, len(fine)):
                existing_pairs.add(tuple(sorted((fine[i], fine[j]))))
        for w in fine:
            word_group_count[w] = word_group_count.get(w, 0) + 1

    print("最终可用新组", len(picked), "覆盖单词", sum(len(g) for g in picked))
    for g in picked[:8]:
        print("   ", g)

    if args.dry:
        print("dry-run，不写库")
        return

    cur = conn.cursor()
    n = 0
    for g in picked:
        cur.execute("INSERT INTO similar_groups(reason) VALUES (?)",
                    ("形近词组 · 自动归组（编辑距离）",))
        gid = cur.lastrowid
        for i, w in enumerate(g):
            info = words[w]
            cur.execute(
                "INSERT INTO similar_words(group_id, word_id, word, phonetic, pos, meaning, ord) "
                "VALUES (?,?,?,?,?,?,?)",
                (gid, info["id"], info["word"], info["phonetic"] or "",
                 "", (info["meaning"] or "")[:60], i))
        n += 1
    conn.commit()
    print("写入组数", n)
    print("总组数", conn.execute("SELECT COUNT(*) FROM similar_groups").fetchone()[0])
    print("总成员", conn.execute("SELECT COUNT(*) FROM similar_words").fetchone()[0])
    print("外键检查", conn.execute("PRAGMA foreign_key_check").fetchall())


if __name__ == "__main__":
    main()