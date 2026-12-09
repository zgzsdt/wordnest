# -*- coding: utf-8 -*-
"""重建形近词组：以两份 docx 的词条编排顺序为准，用编辑距离做「两两约束」聚类。

和旧的 enrich_similar.py 的区别：
1. 旧脚本只读四六级文档的表格（124 张表），考研那份（纯段落、无表格）完全没用上；
2. 旧脚本的自动组是「以一个词为中心找相似词」，容易把 conversion / convention
   这种自成一组的词硬塞进 grand / grant / grind 的组里；
   这里改成「新词必须和组内每一个词都形近」才加入，组内任意两词都成立。

用法：
    python tools/rebuild_similar.py --dry    # 只统计，不写库
    python tools/rebuild_similar.py          # 备份后重建
"""
import argparse
import os
import re
import shutil
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC_CET = r"C:\Users\27916\Desktop\考研\英语\英语资料\大学英语四六级大纲词汇形近易混词（完整版）.docx"
DOC_KY = r"C:\Users\27916\Desktop\考研\英语\英语资料\考研形近词整理第一部分(1).docx"

WORD_RE = re.compile(r"[A-Za-z][A-Za-z\-']{2,}")
MAX_SIZE = 5


def lev(a, b, cap=3):
    """带提前退出的编辑距离。"""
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


def near(a, b):
    """形近判据：距离 1，或同首字母且距离 ≤2，或短词是长词的子串。"""
    if a == b or len(a) < 3 or len(b) < 3:
        return False
    d = lev(a, b, 3)
    if d <= 1:
        return True
    if a[0] == b[0] and d <= 2 and abs(len(a) - len(b)) <= 2:
        return True
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    return len(short) >= 4 and short in long_


def cet_sequence(path):
    """四六级：段落里以 ※ / ★ 开头的词条，按文档顺序。"""
    from docx import Document
    doc = Document(path)
    seq = []
    for p in doc.paragraphs:
        t = p.text.strip()
        if not t:
            continue
        m = re.match(r"^[※★*·\s]*([A-Za-z][A-Za-z\-']{2,})", t)
        if m:
            seq.append(m.group(1).lower())
    return seq


def ky_sequence(path):
    """考研：整份是「单词 释义」流水排版，一行里可能粘着好几个词，全部按出现顺序取。"""
    from docx import Document
    doc = Document(path)
    seq = []
    for p in doc.paragraphs:
        t = p.text.strip()
        if not t:
            continue
        for m in WORD_RE.finditer(t):
            seq.append(m.group(0).lower())
    return seq


def cluster(seq):
    """顺序聚类：新词要跟当前组每个词都形近才进组，否则另起一组。"""
    groups, cur = [], []
    for w in seq:
        if not cur:
            cur = [w]
            continue
        if len(cur) < MAX_SIZE and all(near(w, x) for x in cur):
            cur.append(w)
        else:
            if len(cur) >= 2:
                groups.append(cur)
            cur = [w]
    if len(cur) >= 2:
        groups.append(cur)
    return groups


def auto_groups(words):
    """文档没覆盖到的词，用同首字母 + 长度相邻的桶做「两两约束」自动补组。"""
    buckets = {}
    for w in words:
        if len(w) < 4 or not w.isalpha() or "-" in w:
            continue
        buckets.setdefault((w[0], len(w) // 2), []).append(w)
    out = []
    for key in sorted(buckets):
        pool = sorted(buckets[key])
        used = set()
        for a in pool:
            if a in used:
                continue
            cur = [a]
            for b in pool:
                if b == a or b in used or abs(len(a) - len(b)) > 1:
                    continue
                if all(near(b, x) for x in cur):
                    cur.append(b)
                if len(cur) >= 4:
                    break
            if len(cur) >= 2:
                used.update(cur)
                out.append(cur)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    conn = sqlite3.connect(os.path.join(BASE, "words.db"))
    conn.row_factory = sqlite3.Row
    words = {}
    for r in conn.execute("SELECT id, word, phonetic, meaning FROM words"):
        words[r["word"].lower()] = dict(r)
    print("词库单词数", len(words))

    cands = []  # (members, source)
    for path, reader, label in (
            (DOC_CET, cet_sequence, "四六级文档"),
            (DOC_KY, ky_sequence, "考研文档")):
        if not os.path.exists(path):
            print("缺文件", path)
            continue
        seq = reader(path)
        gs = cluster(seq)
        hit = sum(1 for g in gs if sum(1 for w in g if w in words) >= 2)
        print(f"{label}: 词条 {len(seq)} 个 / 组 {len(gs)} 个 / 词库能凑齐的 {hit} 组")
        for g in gs:
            cands.append((g, label))

    auto = auto_groups(list(words))
    print("自动补充候选组", len(auto), "个")
    for g in auto:
        cands.append((g, "编辑距离"))

    # 对齐词库 + 去重 + 一个词最多 3 组
    seen, picked, per_word = set(), [], {}
    for members, label in cands:
        g = [w for w in dict.fromkeys(members) if w in words]
        if len(g) < 2:
            continue
        sig = tuple(sorted(g))
        if sig in seen:
            continue
        if any(per_word.get(w, 0) >= 3 for w in g):
            continue
        seen.add(sig)
        picked.append((g, label))
        for w in g:
            per_word[w] = per_word.get(w, 0) + 1

    covered = len(per_word)
    print(f"\n可用组 {len(picked)} 个 / 覆盖单词 {covered} 个（词库 {len(words)} 词，占 {covered*100//len(words)}%）")
    print("样例：")
    for g, label in picked[:12]:
        print("   ", " / ".join(g), "  ←", label)

    idx = {}
    for g, label in picked:
        for w in g:
            idx.setdefault(w, []).append(g)
    print("\n目标词命中：")
    for t in ("aboard", "abroad", "abound", "adapt", "adopt", "adept",
              "altitude", "latitude", "attitude", "accumulate", "abandon",
              "accent", "method", "model", "metal", "mental",
              "approach", "desert", "assure", "assume",
              "grand", "grant", "conversion", "convention"):
        gs = idx.get(t, [])
        print("  ", t + ": " + ("; ".join(" / ".join(g) for g in gs) if gs else "(无)"))

    print("\n现有：")
    print("  组", conn.execute("SELECT COUNT(*) FROM similar_groups").fetchone()[0],
          "成员", conn.execute("SELECT COUNT(*) FROM similar_words").fetchone()[0])

    if args.dry:
        print("\ndry-run，不写库")
        return

    bak = os.path.join(BASE, "words.db.before-rebuild.bak")
    shutil.copyfile(os.path.join(BASE, "words.db"), bak)
    print("已备份", bak)

    cur = conn.cursor()
    cur.execute("DELETE FROM similar_words")
    cur.execute("DELETE FROM similar_groups")
    n = 0
    for members, label in picked:
        cur.execute("INSERT INTO similar_groups(reason) VALUES (?)",
                    ("形近词组 · " + label + "编排顺序",))
        gid = cur.lastrowid
        for i, w in enumerate(members):
            info = words[w]
            cur.execute(
                "INSERT INTO similar_words(group_id, word_id, word, phonetic, pos, meaning, ord) "
                "VALUES (?,?,?,?,?,?,?)",
                (gid, info["id"], info["word"], info["phonetic"] or "", "",
                 (info["meaning"] or "")[:60], i))
        n += 1
    conn.commit()
    print("写入组数", n)
    print("总组数", conn.execute("SELECT COUNT(*) FROM similar_groups").fetchone()[0])
    print("总成员", conn.execute("SELECT COUNT(*) FROM similar_words").fetchone()[0])
    print("外键检查", conn.execute("PRAGMA foreign_key_check").fetchall())


if __name__ == "__main__":
    main()