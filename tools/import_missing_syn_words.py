# -*- coding: utf-8 -*-
"""把「近义指向了、但词库里没有」的单词从有道词典查回来收录。

背景：`word_synonyms.syn_word` 里有一批词根本不在 `words` 表（1,149 个：848 单词 + 301 词组），
点进去没有词条、图上也不出节点，等于关系是断的。这个脚本负责把其中的单个单词补进词库：

  · 音标、中文释义都取自有道 `dict.youdao.com/jsonapi`（免费、无需 key）；
  · 只收单个单词（`capability`、`peek` 这种）。带空格的词组（`build up`、`lead to`）先跳过，
    它们更适合做成搭配，不是词条；
  · 查不到中文释义的跳过，不硬塞；
  · 每收一个词，同时建第 1 个义项，这样原先把关系写在别人身上的那些行，一挂就能在图上看见。

幂等：已存在的词不动，重复跑只会补新的。

用法：
    python tools/import_missing_syn_words.py --dry          # 只看要收多少
    python tools/import_missing_syn_words.py --limit 20     # 先试收 20 个
    python tools/import_missing_syn_words.py                # 全量
"""
import argparse
import json
import os
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")

WORD_RE = re.compile(r"^[a-z][a-z\-']*$")


def youdao(w):
    u = "https://dict.youdao.com/jsonapi?q=" + urllib.parse.quote(w)
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    d = json.load(urllib.request.urlopen(req, timeout=12))

    def walk_phon(o):
        if isinstance(o, dict):
            if o.get("ukphone") or o.get("usphone"):
                return o
            for v in o.values():
                r = walk_phon(v)
                if r:
                    return r
        elif isinstance(o, list):
            for v in o:
                r = walk_phon(v)
                if r:
                    return r
        return None

    p = walk_phon(d) or {}
    phon = (p.get("ukphone") or p.get("usphone") or "").strip()
    trs = []
    for wd in (d.get("ec") or {}).get("word") or []:
        for t in wd.get("trs") or []:
            tr = (t.get("tr") or [{}])[0].get("l", {}).get("i", [""])[0]
            tr = (tr or "").strip()
            if tr and "【名】" not in tr:        # 人名义不要去
                trs.append(tr)
    if not trs:
        fy = ((d.get("fanyi") or {}).get("tran") or "").strip()
        if fy and "【名】" not in fy:
            trs.append(fy)
    return phon, "；".join(t[:60] for t in trs[:2])


def fetch(w):
    for _ in range(2):
        try:
            phon, zh = youdao(w)
            if zh:
                return w, phon, zh
        except Exception:
            time.sleep(1.2)
    return w, "", ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    have = set(r["word"].lower() for r in con.execute("SELECT word FROM words"))
    miss = sorted(set((r[0] or "").strip().lower() for r in
                      con.execute("SELECT syn_word FROM word_synonyms")) - have - {""})
    singles = [w for w in miss if WORD_RE.match(w)]
    phrases = [w for w in miss if not WORD_RE.match(w)]
    print("缺失 %d 个：单词 %d、词组 %d（词组这轮不处理）" % (len(miss), len(singles), len(phrases)))
    if args.limit:
        singles = singles[:args.limit]
    print("本次处理 %d 个单词" % len(singles))
    if args.dry:
        print("  " + ", ".join(singles[:30]))
        return 0

    ok, fail = 0, []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i, (w, phon, zh) in enumerate(pool.map(fetch, singles), 1):
            if not zh:
                fail.append(w)
                continue
            phon = ("/" + phon + "/") if phon and not phon.startswith("/") else phon
            cur = con.execute(
                "INSERT OR IGNORE INTO words(word, phonetic, pos, meaning, source, level) "
                "VALUES (?,?,?,?,?,?)", (w, phon, "", zh, "dict", "")).lastrowid
            if not cur:
                continue
            con.execute("INSERT INTO word_senses(word_id, sense_no, pos, meaning) "
                        "VALUES (?,1,?,?)", (cur, "", zh))
            ok += 1
            if i % 50 == 0:
                con.commit()
                print("  …已处理 %d / %d" % (i, len(singles)))
    con.commit()
    left = con.execute("SELECT COUNT(*) FROM words").fetchone()[0]
    print("收录 %d 个，查不到释义 %d 个；words 现在 %d 个" % (ok, len(fail), left))
    if fail:
        print("  查不到：" + ", ".join(fail[:60]))
    return 0


if __name__ == "__main__":
    sys.exit(main())