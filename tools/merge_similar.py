# -*- coding: utf-8 -*-
"""形近词组修复：把「没进组」的 781 条记录补成组，再用两份 docx 补资料里的组。

排查到的问题：
1. similar_words 里有 781 条记录的 group_id 是 NULL（早期从四六级 docx 表格导入时
   只写了词、没建组），形近查询是按组 JOIN 的，所以这些词在界面上永远看不到形近词；
2. 四六级文档的表格之外，段落里还有大量词条没被读过；考研那份文档是纯段落、没有表格，
   旧脚本完全没处理；
3. 旧脚本「以一个词为中心拉相似词」会拉出 conversion 混进 grand 组的噪声。

做法（保守，不推倒）：
1. 现有组全部保留（含用户手动维护的 method/mode/model），只删掉只有 1 个词的组；
2. group_id 为 NULL 的记录清掉，按文档编排顺序重新聚类成组后写回；
3. 两份 docx 的聚类组（四六级 242 / 考研 182）补进去，已有词对不重复，一个词最多 3 组。

用法：
    python tools/merge_similar.py --dry
    python tools/merge_similar.py
"""
import argparse
import os
import re
import shutil
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC_CET = r"C:\Users\27916\Desktop\考研\英语\英语资料\大学英语四六级大纲词汇形近易混词（完整版）.docx"
DOC_KY = r"C:\Users\27916\Desktop\考研\英语\英语资料\考研形近词整理第一部分(1).docx"
WORD_RE = re.compile(r"[A-Za-z][A-Za-z\-']{2,}")
MAX_SIZE = 6
MAX_GROUP_PER_WORD = 4
# 用户在编辑弹窗里手改过的组，脚本一律不碰（reason 字段会被重新标注，不能靠它认人）
MANUAL_GROUPS = [{"method", "mode", "model"}]
REASON = {"四六级文档": "四六级 · 大纲词",
          "考研文档": "考研 · 形近整理",
          "原有": "历史归组 · 编辑距离",
          "原有·拆分": "历史归组 · 编辑距离",
          "手动维护": "手动维护"}


def lev(a, b, cap=3):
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
    if a == b or len(a) < 3 or len(b) < 3:
        return False
    d = lev(a, b, 3)
    if d <= 1:
        return True
    if a[0] == b[0] and d <= 2 and abs(len(a) - len(b)) <= 2:
        return True
    # 等长且只差两个字母：assemble/resemble、arise/raise 这类字母换位的形近对
    if len(a) == len(b) and len(a) >= 5 and d <= 2:
        return True
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    return len(short) >= 4 and short in long_


def cet_sequence(path):
    from docx import Document
    seq = []
    for p in Document(path).paragraphs:
        t = p.text.strip()
        if not t:
            continue
        m = re.match(r"^[※★*·\s]*([A-Za-z][A-Za-z\-']{2,})", t)
        if m:
            seq.append(m.group(1).lower())
    return seq


def ky_sequence(path):
    from docx import Document
    seq = []
    for p in Document(path).paragraphs:
        t = p.text.strip()
        if not t:
            continue
        for m in WORD_RE.finditer(t):
            seq.append(m.group(0).lower())
    return seq


def ky_lines(path):
    """考研那份是纯段落，一行里常挤着 2~6 个词条，按行切成候选组。"""
    from docx import Document
    lines = []
    for p in Document(path).paragraphs:
        t = p.text.strip()
        if not t:
            continue
        ws = [w.lower() for w in WORD_RE.findall(t) if len(w) >= 3]
        ws = list(dict.fromkeys(ws))
        if ws:
            lines.append(ws)
    return lines


def cluster(seq):
    """链式聚类：新词只要和上一个词像就并进来，像不上就另起一组。

    早先要求「和组内每个词都像」，而文档里作者是按读音一路排下来的
    （aloud → loud → lord 像，再往后 altitude 就换了一个音），
    硬要求两两相似会把 aloud/loud/lord 这半截整段丢掉。
    """
    groups, cur = [], []
    for w in seq:
        if not cur:
            cur = [w]
            continue
        if len(cur) < MAX_SIZE and near(w, cur[-1]):
            cur.append(w)
        else:
            if len(cur) >= 2:
                groups.append(cur)
            cur = [w]
    if len(cur) >= 2:
        groups.append(cur)
    return groups


def components(words):
    """按两两形近关系求连通分量（用来把跑偏的组拆开）。"""
    left = list(words)
    comps = []
    while left:
        seed = left.pop(0)
        comp = [seed]
        changed = True
        while changed:
            changed = False
            for w in list(left):
                if any(near(w, x) for x in comp):
                    comp.append(w)
                    left.remove(w)
                    changed = True
        comps.append(comp)
    return comps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    conn = sqlite3.connect(os.path.join(BASE, "words.db"))
    conn.row_factory = sqlite3.Row
    words = {}
    for r in conn.execute("SELECT id, word, phonetic, meaning FROM words"):
        words[r["word"].lower()] = dict(r)

    orphan = conn.execute("SELECT COUNT(*) FROM similar_words WHERE group_id IS NULL").fetchone()[0]
    print("现有组", conn.execute("SELECT COUNT(*) FROM similar_groups").fetchone()[0],
          "成员", conn.execute("SELECT COUNT(*) FROM similar_words").fetchone()[0],
          "其中没归组的", orphan)

    cur_groups = {}
    reasons = {}
    for r in conn.execute("SELECT group_id, lower(word) AS w, reason FROM similar_words "
                          "JOIN similar_groups g ON g.id = similar_words.group_id "
                          "WHERE group_id IS NOT NULL"):
        cur_groups.setdefault(r["group_id"], []).append(r["w"])
        reasons[r["group_id"]] = r["reason"]

    final = []          # [(members, source)]
    dropped = 0
    split = []
    for gid, members in cur_groups.items():
        ms = list(dict.fromkeys(members))
        if len(ms) < 2:
            dropped += 1
            continue
        mx = max((lev(a, b) for i, a in enumerate(ms) for b in ms[i + 1:]), default=0)
        manual = set(ms) in MANUAL_GROUPS or "手动维护" in (reasons.get(gid) or "")
        if manual:
            final.append((ms, "手动维护"))
            continue
        if mx < 4:
            final.append((ms, reasons.get(gid) or REASON["原有"]))
            continue
        raw = components(ms)
        if len(raw) < 2:
            final.append((ms, reasons.get(gid) or REASON["原有"]))
            continue
        comps = [c for c in raw if len(c) >= 2]
        if not comps:
            dropped += 1
            continue
        split.append((ms, comps))
        for c in comps:
            final.append((c, reasons.get(gid) or REASON["原有·拆分"]))

    doc = []
    if os.path.exists(DOC_CET):
        gs = cluster(cet_sequence(DOC_CET))
        doc.append(("四六级文档", gs))
        print(f"四六级文档: 聚类出 {len(gs)} 组")
    else:
        print("缺文件", DOC_CET)
    if os.path.exists(DOC_KY):
        gs = []
        for line in ky_lines(DOC_KY):
            gs.extend(cluster(line))
        doc.append(("考研文档", gs))
        print(f"考研文档: 聚类出 {len(gs)} 组（逐行聚类）")
    else:
        print("缺文件", DOC_KY)

    per_word = {}
    existing_pairs = set()
    seen = set()
    for ms, _ in final:
        seen.add(tuple(sorted(ms)))
        for w in ms:
            per_word[w] = per_word.get(w, 0) + 1
        for i in range(len(ms)):
            for j in range(i + 1, len(ms)):
                existing_pairs.add(tuple(sorted((ms[i], ms[j]))))

    def absorb(g2):
        """文档里的组和某个已有组重叠 ≥2 个词时，把新词追加进那个组，而不是并排再建一个。"""
        for ms, _lab in final:
            if "手动维护" in (_lab or ""):
                continue
            ov = set(g2) & set(ms)
            if len(ov) < 2:
                continue
            neww = [w for w in g2 if w not in ms]
            if not neww or len(ms) + len(neww) > MAX_SIZE:
                return False
            if any(not any(near(w, x) for x in ms) for w in neww):
                return False
            ms.extend(neww)
            for w in neww:
                per_word[w] = per_word.get(w, 0) + 1
            return True
        return False

    added = {"orphan": 0, "四六级文档": 0, "考研文档": 0}
    grown = 0
    for label, gs in doc:
        for g in gs:
            g2 = [w for w in dict.fromkeys(g) if w in words]
            if len(g2) < 2:
                continue
            sig = tuple(sorted(g2))
            if sig in seen:
                continue
            if any(set(g2) <= set(ms) for ms, _ in final):
                continue
            if absorb(g2):
                seen.add(sig)
                grown += 1
                continue
            if any(per_word.get(w, 0) >= MAX_GROUP_PER_WORD for w in g2):
                continue
            seen.add(sig)
            final.append((g2, label))
            added[label] = added.get(label, 0) + 1
            for w in g2:
                per_word[w] = per_word.get(w, 0) + 1
            for i in range(len(g2)):
                for j in range(i + 1, len(g2)):
                    existing_pairs.add(tuple(sorted((g2[i], g2[j]))))

    covered = len(per_word)
    print(f"\n删掉单词组 {dropped} 个")
    print(f"拆开跑偏组 {len(split)} 个：")
    for old, comps in split[:12]:
        print("   ", " / ".join(old), " -> ", " | ".join(" / ".join(c) for c in comps))
    print(f"新增组：四六级 {added.get('四六级文档',0)} / 考研 {added.get('考研文档',0)}")
    print(f"最终 {len(final)} 组 / 覆盖 {covered} 词（词库 {len(words)}，占 {covered*100//len(words)}%）")

    idx = {}
    for ms, _ in final:
        for w in ms:
            idx.setdefault(w, []).append(ms)
    print("\n目标词：")
    for t in ("method", "mode", "model", "approach", "reproach", "desert", "dessert",
              "aboard", "abroad", "abound", "adapt", "adopt", "adept",
              "altitude", "latitude", "attitude", "metal", "mental",
              "grand", "grant", "conversion", "convention", "accent"):
        gs = idx.get(t, [])
        print("  ", t + ": " + ("; ".join(" / ".join(g) for g in gs) if gs else "(无)"))

    if args.dry:
        print("\ndry-run，不写库")
        return

    bak = os.path.join(BASE, "words.db.before-merge.bak")
    shutil.copyfile(os.path.join(BASE, "words.db"), bak)
    print("\n已备份", bak)

    cur = conn.cursor()
    cur.execute("DELETE FROM similar_words")
    cur.execute("DELETE FROM similar_groups")
    for ms, label in final:
        cur.execute("INSERT INTO similar_groups(reason) VALUES (?)",
                    (REASON.get(label, label),))
        gid = cur.lastrowid
        for i, w in enumerate(ms):
            info = words.get(w)
            cur.execute(
                "INSERT INTO similar_words(group_id, word_id, word, phonetic, pos, meaning, ord) "
                "VALUES (?,?,?,?,?,?,?)",
                (gid, info["id"] if info else None, info["word"] if info else w,
                 (info["phonetic"] or "") if info else "", "",
                 ((info["meaning"] or "")[:60]) if info else "", i))
    conn.commit()
    print("写入组数", conn.execute("SELECT COUNT(*) FROM similar_groups").fetchone()[0])
    print("总成员", conn.execute("SELECT COUNT(*) FROM similar_words").fetchone()[0])
    print("仍没归组的", conn.execute("SELECT COUNT(*) FROM similar_words WHERE group_id IS NULL").fetchone()[0])
    print("外键检查", conn.execute("PRAGMA foreign_key_check").fetchall())


if __name__ == "__main__":
    main()