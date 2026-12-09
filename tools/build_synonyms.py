# -*- coding: utf-8 -*-
"""按中文释义给全库补近义词，让词群图不再只有一个义项节点。

现状：word_synonyms 只有 133 条（47 个词），5,669 个词里绝大多数点开只有一个
义项和一个「＋ 补关系」空节点。adequate（充足的）就是个例子——库里明明有
ample（充足的）、sufficient（足够的）、enough（足够），却没连起来。

规则（保守，宁可少连也不要乱连）：
1. 把每个词的释义（主干 + 各义项）按顿号、逗号、分号拆成"释义单元"；
2. 单元做归一化：去掉末尾的"的 / 地 / 得 / 性 / 化"，去掉开头的"使 / 变得 / 变得很"，
   这样「充足的 / 足够的 / 足够」能对齐到同一个单元；
3. 同一个单元下的词互为近义，每个词最多保留 MAX_SYN 个近义词
   （优先取真题频次高的，其次按字母序，保证每次跑结果一致）；
4. 已经有近义关系的词不重复写；关系写单行即可，图上的"反向近义"是由
   /api/word/<id> 的 inbound 查出来的，不需要双向插两遍。

用法：
    python tools/build_synonyms.py --dry
    python tools/build_synonyms.py
"""
import argparse
import os
import re
import sqlite3
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPLIT = re.compile(r"[、，,;；/|]+")
TAIL = re.compile(r"(的|地|得|性|化)$")
HEAD = re.compile(r"^(使|使得|变得|变|造成|令人)")
MAX_SYN = 4

# 同一个意思在词库里常被写成不同的中文（充足 / 足够 / 充分），光靠字符串相等会漏掉一大半。
# 这里把常见的近义写法归成一个簇，簇里任意两个词的释义都算同一个意思。
ALIAS = [
    ["充足", "足够", "充分", "充裕", "富足", "足量"],
    ["放弃", "抛弃", "遗弃", "舍弃", "丢弃", "摒弃", "丢下"],
    ["减少", "削减", "降低", "减轻", "减缩", "减弱", "下降"],
    ["增加", "增长", "增添", "提高", "增大", "上升", "增强"],
    ["重要", "重大", "要紧", "关键", "重要性"],
    ["困难", "艰难", "费劲", "艰巨", "吃力"],
    ["快速", "迅速", "敏捷", "急速", "飞快", "迅猛"],
    ["巨大", "庞大", "宏大", "硕大", "巨型"],
    ["错误", "差错", "谬误", "过错", "失误"],
    ["谨慎", "小心", "慎重", "审慎", "仔细"],
    ["获得", "获取", "得到", "取得", "赢得"],
    ["开始", "着手", "开端", "起始", "起步"],
    ["承认", "认可", "供认", "承认错误"],
    ["改变", "变更", "改动", "转变", "更改"],
    ["混乱", "杂乱", "紊乱", "凌乱"],
    ["管理", "治理", "经营", "掌管"],
    ["部分", "局部", "一部分", "片段"],
    ["一致", "相符", "吻合", "吻合的"],
    ["仅仅", "只", "只不过", "仅仅地"],
    ["相反", "相对", "对立", "反之"],
    ["害怕", "恐惧", "惊恐", "惧怕", "畏惧"],
    ["生气", "愤怒", "恼火", "发怒"],
    ["高兴", "愉快", "开心", "欢喜", "喜悦"],
    ["美丽", "漂亮", "优美", "好看"],
    ["安静", "寂静", "宁静", "平静"],
    ["明显", "显著", "清晰", "显眼"],
    ["帮助", "协助", "援助", "帮忙"],
    ["阻止", "阻止住", "阻碍", "阻挡", "制止"],
    ["允许", "准许", "许可", "答应"],
    ["需要", "必需", "需求", "要求"],
]

_ALIAS_MAP = {}
for _cluster in ALIAS:
    for _u in _cluster:
        _ALIAS_MAP[_u] = _cluster[0]


def norm(u):
    u = u.strip().strip("。.（）()\u3000 ")
    u = u.replace("…", "").replace("...", "")
    u = HEAD.sub("", u)
    u = TAIL.sub("", u)
    return u.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    db = sqlite3.connect(os.path.join(BASE, "words.db"))
    db.row_factory = sqlite3.Row
    cur = db.cursor()

    words = {r["id"]: dict(r) for r in cur.execute(
        "SELECT id, word, meaning, pos, freq, level FROM words")}
    senses = defaultdict(list)
    for r in cur.execute("SELECT id, word_id, sense_no, meaning FROM word_senses "
                         "ORDER BY word_id, sense_no, id"):
        senses[r["word_id"]].append(dict(r))

    # 词 -> [(sense_id, 原义项释义, 归一化单元)]
    word_units = defaultdict(list)
    for wid, w in words.items():
        texts = []
        if w["meaning"]:
            texts.append((None, w["meaning"]))
        for s in senses.get(wid, []):
            if s["meaning"] and s["meaning"] != w["meaning"]:
                texts.append((s["id"], s["meaning"]))
        for sid, text in texts:
            for raw in SPLIT.split(text):
                u = norm(raw)
                if 2 <= len(u) <= 14:
                    word_units[wid].append((sid, text.strip(), u))

    # 单元 -> 词集合（先按近义簇归并，再统计）
    by_unit = defaultdict(set)
    for wid, lst in word_units.items():
        for _sid, _t, u in lst:
            by_unit[_ALIAS_MAP.get(u, u)].add(wid)

    existing = set()
    for r in cur.execute("SELECT word_id, lower(syn_word) FROM word_synonyms"):
        existing.add((r[0], r[1]))

    order = sorted(words, key=lambda i: (-(words[i]["freq"] or 0), words[i]["word"].lower()))
    picked = defaultdict(list)          # wid -> [(syn_word, syn_meaning, unit)]
    for wid in order:                  # 按频次高的词先挑，保证结果稳定
        if len(picked[wid]) >= MAX_SYN:
            continue
        for sid, text, u in word_units.get(wid, []):
            if len(picked[wid]) >= MAX_SYN:
                break
            key = _ALIAS_MAP.get(u, u)
            peers = [x for x in by_unit[key] if x != wid]
            peers.sort(key=lambda i: (-(words[i]["freq"] or 0), words[i]["word"].lower()))
            for p in peers:
                if len(picked[wid]) >= MAX_SYN:
                    break
                if words[p]["word"].lower() == words[wid]["word"].lower():
                    continue
                if any(x[0] == words[p]["word"] for x in picked[wid]):
                    continue
                picked[wid].append((words[p]["word"], words[p]["meaning"], key))

    total = sum(len(v) for v in picked.values())
    covered = sum(1 for v in picked.values() if v)
    print(f"释义单元 {len(by_unit)} 个，能给 {covered} 个词补近义（占词库 {covered*100//len(words)}%）")
    print(f"将新增 {total} 条近义关系（每词最多 {MAX_SYN} 个）")

    for t in ("adequate", "enough", "sufficient", "ample", "abandon", "reduce", "important"):
        row = cur.execute("SELECT id FROM words WHERE lower(word)=?", (t,)).fetchone()
        if not row:
            print(f"  {t:11s} 不在词库")
            continue
        lst = [f"{w}({u})" for w, _m, u in picked.get(row["id"], [])]
        print(f"  {t:11s} -> {' / '.join(lst) if lst else '（无可连的近义）'}")

    if args.dry:
        print("\ndry-run，不写库")
        return

    ins = 0
    for wid, items in picked.items():
        for syn, syn_meaning, unit in items:
            if (wid, syn.lower()) in existing:
                continue
            sense_id = next((s["id"] for s in senses.get(wid, []) if unit in s["meaning"] or s["meaning"] == syn_meaning), None)
            if sense_id is None and senses.get(wid):
                sense_id = senses[wid][0]["id"]
            if sense_id is None:
                continue
            cur.execute(
                "INSERT INTO word_synonyms(word_id, sense_id, meaning, syn_word, syn_meaning) "
                "VALUES (?,?,?,?,?)",
                (wid, sense_id, words[wid]["meaning"], syn, syn_meaning))
            existing.add((wid, syn.lower()))
            ins += 1
    db.commit()
    print(f"\n写入 {ins} 条，当前近义总数 {cur.execute('SELECT COUNT(*) FROM word_synonyms').fetchone()[0]}，"
          f"覆盖 {cur.execute('SELECT COUNT(DISTINCT word_id) FROM word_synonyms').fetchone()[0]} 个词")


if __name__ == "__main__":
    main()