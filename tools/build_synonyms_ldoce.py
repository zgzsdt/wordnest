# -*- coding: utf-8 -*-
"""用朗文在线词典补齐「一义多词」：把词条页的 SYN 与 THESAURUS 同义组写进 word_synonyms。

数据来源（同一个词条页两处）：
  1. class="SYN"     —— 义项级同义词，一个义项给 1 个词，最准
  2. class="ThesBox" —— THESAURUS 板块，一个 Section 里若干 Exponent，
                        就是「表达同一意思的其他说法」，一组常有 4~9 个词

对齐规则（关键）：
  库内义项当初就是从朗文抓的，且只保留有英文释义的 Sense，
  所以「朗文有效义项（DEF 非空）序列」与「库内 sense_no 序列」天然同序：
    · 两边数量相等 → 严格按序对齐，SYN 与 THESAURUS 组都写
    · 数量不等     → 只按序写 SYN，THESAURUS 组整词跳过（组粒度大，错位杀伤大）

用法：
  python tools/build_synonyms_ldoce.py --dry --limit 30     # 只看命中，不写库
  python tools/build_synonyms_ldoce.py --limit 300          # 写前 300 个
  python tools/build_synonyms_ldoce.py                      # 全量（断点续跑，已抓过的走缓存）
  python tools/build_synonyms_ldoce.py --only absurd,shy    # 指定词
"""
import argparse
import os
import random
import re
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import ldoce_thes as T  # noqa: E402

DB = os.path.join(ROOT, "words.db")

# 虚词没有同义词，跳过：介词、连词、功能词、数词、代词、限定词、冠词
VIRTUAL = ("介词", "连词", "功能词", "数词", "代词", "限定词", "冠词")

ZH_RE = re.compile(r"[\u4e00-\u9fa5]")
WORD_OK = re.compile(r"^[a-zA-Z][a-zA-Z\-' ]{0,40}$")


def is_virtual(pos):
    return any(v in (pos or "") for v in VIRTUAL)


def clean_exp(exp):
    """'absurd/ludicrous' → ['absurd', 'ludicrous']；顺手过滤掉不适合当词卡的条目"""
    parts = []
    for p in re.split(r"[/,]", exp):
        p = p.strip().lower()
        p = re.sub(r"\s*\(.*?\)\s*", "", p)
        # 粘连的占位符（scan something 会解析成 scansomething）直接把尾巴剥掉
        p = re.sub(r"(something|somebody|someone)$", "", p).strip()
        if not p or not WORD_OK.match(p) or len(p) > 26:
            continue
        # 超过两个词的短语是搭配不是同义词（in bad condition / a large number of）
        if len(p.split()) > 2:
            continue
        # 「carry out something」这类带占位符的短语记不住，丢弃
        if " something" in p or " somebody" in p or " someone" in p:
            continue
        parts.append(p.strip())
    return parts


def load_lib(conn):
    """库内：每个词的义项序列 + 已有近义词集合"""
    senses = {}
    for wid, word, pos, fq in conn.execute(
            "SELECT id, word, pos, COALESCE(freq,0) FROM words ORDER BY id"):
        senses[wid] = {"word": word, "pos": pos, "freq": fq, "rows": []}
    for sid, wid, no, meaning in conn.execute(
            "SELECT id, word_id, sense_no, meaning FROM word_senses ORDER BY word_id, sense_no"):
        if wid in senses:
            senses[wid]["rows"].append({"sense_id": sid, "no": no, "meaning": meaning or ""})
    existing = {}
    for wid, sid, syn in conn.execute(
            "SELECT word_id, sense_id, syn_word FROM word_synonyms"):
        existing.setdefault(wid, set()).add((sid, (syn or "").lower()))
    word_zh = {}
    for word, meaning in conn.execute("SELECT word, meaning FROM words"):
        word_zh[(word or "").lower()] = (meaning or "").strip()
    return senses, existing, word_zh


def pick_groups(groups, lib_rows, word):
    """同义组拆成两份：{库内义项序号: [词]}
    self_map  组里含「本词」—— 这一组就是本词的近义集合，最可信
    other_map 组里不含本词 —— 是同义场里的其他说法，作补充
    """
    self_map, other_map = {}, {}
    for g in groups:
        members = []
        for m in g["members"]:
            members.extend(clean_exp(m["exp"]))
        if not members:
            continue
        others = [m for m in members if m != word]
        if not others:
            continue
        idx = g["sense_no"] - 1  # 朗文 sense 编号跳号时按序落位
        if idx < 0 or idx >= len(lib_rows):
            idx = 0
        target = self_map if word in members else other_map
        target.setdefault(idx, [])
        for m in others:
            if m not in target[idx]:
                target[idx].append(m)
    return self_map, other_map


def process(job, args, lib, existing, word_zh):
    wid = job
    info = lib[wid]
    word = info["word"]
    rows = info["rows"]
    if not rows:
        return None
    parsed = T.lookup(word, timeout=25)
    time.sleep(random.uniform(0.15, 0.45))  # 对站点保持礼貌
    if not parsed:
        return {"wid": wid, "word": word, "status": "no_page", "added": 0}

    # 朗文有效义项（DEF 非空）
    valid = [s for s in parsed["senses"] if s["def"]]
    syn = parsed["syn"]
    groups = pick_groups(parsed["groups"], rows, word)

    adds = []  # [(sense_id, lib_meaning, syn_word, syn_meaning)]
    MAX_PER_SENSE = 8

    def push(row, cands):
        n = 0
        for c in cands:
            if n >= MAX_PER_SENSE:
                break
            if not c or c == word:
                continue
            if (row["sense_id"], c) in existing.get(wid, set()):
                continue
            if any(a[0] == row["sense_id"] and a[2] == c for a in adds):
                continue
            adds.append((row["sense_id"], row["meaning"], c, word_zh.get(c, "")))
            n += 1

    if len(rows) == 1:
        # 库内单义项：词义本身是多义合并（库里 meaning 就写成「问题、期刊、发布」），
        # 所以把该词各义项的说法合并挂到这一条：
        #   SYN 最准 → 含本词的组次之 → 不含本词的组只在前面凑不满 3 个时才用
        row = rows[0]
        self_map, other_map = groups
        # SYN 只认朗文第一个义项：flight / nurse / charge 这类多义词，第二个义项的
        # SYN 是"一群鸟 / 哺乳 / 指控"，挂到库内合并后的释义上就串味了
        first_no = valid[0]["no"] if valid else None
        strong = []
        if first_no is not None:
            strong.extend(clean_exp(syn.get(first_no, "")))
        for idx in sorted(self_map):
            strong.extend(self_map[idx])
        push(row, strong)
        # 不含本词的组只在「本词只有一个同义场」时才敢用：
        # flight 这种多义词有好几个互不相干的同义场（航班 / 一段楼梯 / 一群鸟），
        # 混着挂会把 staircase 挂到"航班"义项上，宁可空着
        if len(adds) < 3 and len(other_map) <= 1:
            weak = []
            for idx in sorted(other_map):
                weak.extend(other_map[idx])
            push(row, weak)
        status = "merged"
    elif len(rows) == len(valid):
        self_map, other_map = groups
        for i, row in enumerate(rows):
            no = valid[i]["no"]
            before = len(adds)
            push(row, clean_exp(syn.get(no, "")) + self_map.get(i, []))
            if len(adds) - before < 3 and len(other_map) <= 1:
                push(row, other_map.get(i, []))
        status = "aligned"
    else:
        # 义项数不一致：只按序写 SYN，同义组不写（组粒度大，错位杀伤大）
        for i, row in enumerate(rows[:len(valid)]):
            push(row, clean_exp(syn.get(valid[i]["no"], "")))
        status = "loose"

    return {"wid": wid, "word": word, "status": status,
            "senses": len(rows), "ldoce_senses": len(valid), "adds": adds}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="只统计不写库")
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 个词")
    ap.add_argument("--only", default="", help="指定词，逗号分隔")
    ap.add_argument("--all", action="store_true", help="连已有近义的词一起重抓")
    ap.add_argument("--workers", type=int, default=4, help="并发线程数")
    ap.add_argument("--show", type=int, default=15, help="打印前 N 个样例")
    args = ap.parse_args()

    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA journal_mode=WAL")
    lib, existing, word_zh = load_lib(conn)

    # 选词：默认只处理「义项上一个近义都没有」的实词，按频率从高到低
    have = set(existing.keys())
    targets = []
    for wid, info in lib.items():
        if not info["rows"] or is_virtual(info["pos"]):
            continue
        if not args.all and wid in have:
            continue
        targets.append(wid)
    targets.sort(key=lambda w: (-lib[w]["freq"], lib[w]["word"]))

    if args.only:
        want = {x.strip().lower() for x in args.only.split(",") if x.strip()}
        targets = [w for w in lib if lib[w]["word"].lower() in want]
    if args.limit:
        targets = targets[:args.limit]

    print(f"待处理 {len(targets)} 词，并发 {args.workers}，"
          f"{'只统计不写库' if args.dry else '写库'}")
    t0 = time.time()
    done = 0
    stat = {"ok": 0, "loose": 0, "no_page": 0, "empty": 0}
    added_total = 0
    samples = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for res in pool.map(lambda w: process(w, args, lib, existing, word_zh), targets):
            done += 1
            if not res:
                stat["empty"] += 1
            else:
                stat[res["status"]] = stat.get(res["status"], 0) + 1
                adds = res.get("adds") or []
                if adds:
                    added_total += len(adds)
                    if not args.dry:
                        conn.executemany(
                            "INSERT INTO word_synonyms (word_id, meaning, syn_word, syn_meaning, sense_id)"
                            " VALUES (?,?,?,?,?)",
                            [(res["wid"], a[1], a[2], a[3], a[0]) for a in adds])
                        conn.commit()
                    if len(samples) < args.show:
                        samples.append((res["word"], res["status"], [a[2] for a in adds]))
            if done % 50 == 0:
                print(f"  …{done}/{len(targets)}  已补 {added_total} 条  "
                      f"{time.time()-t0:.0f}s", flush=True)

    print(f"\n完成 {done} 词，用时 {time.time()-t0:.0f}s")
    print(f"  单义项合并 {stat.get('merged',0)}  严格对齐 {stat.get('aligned',0)}  "
          f"仅 SYN {stat.get('loose',0)}  抓不到页 {stat.get('no_page',0)}  无义项 {stat.get('empty',0)}")
    print(f"  新增近义 {added_total} 条")
    print("\n样例：")
    for w, st, syns in samples:
        print(f"  {w:18s}[{st}] {syns[:8]}")
    if args.dry:
        print("\n--dry：未写入数据库")
    else:
        print("总数", conn.execute("SELECT COUNT(*) FROM word_synonyms").fetchone()[0],
              "| 覆盖词数",
              conn.execute("SELECT COUNT(DISTINCT word_id) FROM word_synonyms").fetchone()[0])
    conn.close()


if __name__ == "__main__":
    main()