# -*- coding: utf-8 -*-
"""把「被引用但没进词巢」的词组收进 words，并让两边互相看得见。

来源两处：
  1) reading_synonyms 里 term 没对上词、word_id 为空的（37 条，全是词组：
     attach importance to / pay attention to / a great deal of / build up 这类）
  2) word_synonyms 里 syn_word 不在 words 的（302 个不同说法，也全是词组）

做法：每个词组建一个词条 + 第 1 个义项（释义取它在这张表里的中文义），
音标能查到就填（有道 jsonapi），查不到留空；然后
  · reading_synonyms.word_id 回填，同组（cat）内两两双向连 kind='replace'
  · word_synonyms 里原来 A → 词组 的那条，补上 词组 → A 的反向边（kind 沿用）

用法：python tools/import_phrases.py [--dry] [--limit N]
"""
import argparse
import json
import os
import re
import sqlite3
import sys
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")


def norm(s):
    s = re.sub(r"\s+", " ", (s or "").strip())
    return s


def parse(t):
    """只留下词，不检查是否一致，返回原文与元组"""
    return (t, None)


def synth_phone(con, phrase):
    """有道查不到的词组，退一步用库里每个单词的音标拼：attach importance to
    → /əˈtætʃ ɪmˈpɔːtns tuː/。只要有一个词没音标，就整体留空，不硬凑半截。"""
    tokens = re.findall(r"[A-Za-z][A-Za-z'\-]*", phrase)
    if not tokens:
        return ""
    parts = []
    for tk in tokens:
        r = con.execute("SELECT phonetic FROM words WHERE word=? COLLATE NOCASE LIMIT 1", (tk,)).fetchone()
        ph = (r["phonetic"] or "").strip() if r else ""
        ph = ph.strip("/").strip()
        if not ph:
            return ""
        parts.append(ph)
    return "/" + " ".join(parts) + "/"


def han(s):
    return set(ch for ch in (s or "") if "\u4e00" <= ch <= "\u9fa5")


def phone_of(phrase):
    """有道 jsonapi 取词组音标，查不到返回空串。"""
    u = "https://dict.youdao.com/jsonapi?q=" + urllib.parse.quote(phrase)
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        d = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
    except Exception:
        return ""
    ec = d.get("ec") or {}
    if isinstance(ec, dict):
        ph = ec.get("ukphone") or ec.get("usphone") or ""
        if ph:
            return "/%s/" % ph.strip("/")
        for wd in (ec.get("word") or []):
            ph = wd.get("ukphone") or wd.get("usphone") or ""
            if ph:
                return "/%s/" % ph.strip("/")
    for key in ("fanyi", "blng_sents_part"):
        pass
    return ""


def collect(con):
    """返回 {词组小写: {'term':原文, 'zhs':Counter中文义, 'rows':[reading_synonyms id]}}"""
    have = set(r[0].strip().lower() for r in con.execute("SELECT word FROM words"))
    want = {}

    for r in con.execute("SELECT id, cat, term, zh FROM reading_synonyms WHERE word_id IS NULL"):
        t = norm(r["term"])
        if not t or t.lower() in have:
            continue
        d = want.setdefault(t.lower(), {"term": t, "zhs": Counter(), "rs": [], "syn": []})
        d["zhs"][norm(r["zh"])] += 1
        d["rs"].append(r["id"])

    for r in con.execute("SELECT DISTINCT syn_word, syn_meaning FROM word_synonyms"):
        t = norm(r["syn_word"])
        if not t or t.lower() in have:
            continue
        d = want.setdefault(t.lower(), {"term": t, "zhs": Counter(), "rs": [], "syn": []})
        if norm(r["syn_meaning"]):
            d["zhs"][norm(r["syn_meaning"])] += 1
    return want


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    want = collect(con)
    items = list(want.values())
    if args.limit:
        items = items[:args.limit]
    print("要收进词巢的词组 %d 个" % len(items))
    for d in items[:12]:
        print("   %-26s %s" % (d["term"], d["zhs"].most_common(1)[0][0] if d["zhs"] else "（无中文义）"))
    if args.dry:
        # 顺带统计音标能不能查到（只抽 10 个，别把有道刷爆）
        sample = [d["term"] for d in items[:10]]
        with ThreadPoolExecutor(4) as ex:
            for t, ph in zip(sample, ex.map(phone_of, sample)):
                print("   音标 %-26s %s" % (t, ph or "（查不到）"))
        return 0

    # 1) 建词条 + 义项
    created = 0
    ph_from_dict = ph_from_parts = ph_none = 0
    with ThreadPoolExecutor(6) as ex:
        phones = dict(zip([d["term"] for d in items], ex.map(phone_of, [d["term"] for d in items])))
    for d in items:                      # 有道没给的，用各单词音标拼
        if not phones.get(d["term"]):
            p = synth_phone(con, d["term"])
            if p:
                phones[d["term"]] = p
                ph_from_parts += 1
    for d in items:
        if phones.get(d["term"]):
            ph_from_dict += 1
        else:
            ph_none += 1
    print("音标：有道直接取到 %d 个，用单词音标拼出 %d 个，仍缺 %d 个" % (
        ph_from_dict, ph_from_parts, ph_none))
    for d in items:
        term = d["term"]
        zh = d["zhs"].most_common(1)[0][0] if d["zhs"] else "短语"
        row = con.execute("SELECT id FROM words WHERE word=? COLLATE NOCASE", (term,)).fetchone()
        if row:
            wid = row["id"]
        else:
            wid = con.execute(
                "INSERT INTO words(word, phonetic, pos, meaning, source, level) "
                "VALUES (?,?,?,?, 'phrase', '考研')",
                (term, phones.get(term, ""), "", zh)).lastrowid
            created += 1
        se = con.execute("SELECT id FROM word_senses WHERE word_id=? ORDER BY sense_no LIMIT 1",
                         (wid,)).fetchone()
        if not se:
            con.execute("INSERT INTO word_senses(word_id, sense_no, pos, meaning) VALUES (?,1,'',?)",
                        (wid, zh))
            se = con.execute("SELECT id FROM word_senses WHERE word_id=? ORDER BY sense_no LIMIT 1",
                             (wid,)).fetchone()
        d["wid"] = wid
        d["sense"] = se["id"]
        d["zh"] = zh
        con.commit()
    print("新建词条 %d 个" % created)

    # 2) reading_synonyms 回填 word_id
    for d in items:
        for rid in d["rs"]:
            con.execute("UPDATE reading_synonyms SET word_id=? WHERE id=?", (d["wid"], rid))
    con.commit()

    # 3) 同组（cat）内两两双向 replace
    added = 0
    groups = {}
    for r in con.execute("SELECT cat, term, zh, word_id FROM reading_synonyms WHERE word_id IS NOT NULL"):
        groups.setdefault(r["cat"], []).append(r)
    for cat, rows in groups.items():
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                a, b = rows[i], rows[j]
                if a["word_id"] == b["word_id"]:
                    continue
                if len(han(a["zh"]) & han(b["zh"])) < 2:
                    continue          # 中文义对不上就不连，跟 import_reading_syn_edges 一个口径
                for me, other in ((a, b), (b, a)):
                    ex = con.execute(
                        "SELECT 1 FROM word_synonyms WHERE word_id=? AND lower(syn_word)=lower(?) "
                        "AND COALESCE(kind,'synonym')='replace'",
                        (me["word_id"], other["term"])).fetchone()
                    if ex:
                        continue
                    sid = con.execute("SELECT id FROM word_senses WHERE word_id=? ORDER BY sense_no LIMIT 1",
                                      (me["word_id"],)).fetchone()["id"]
                    con.execute("INSERT INTO word_synonyms(word_id, meaning, syn_word, syn_meaning, "
                                "sense_id, kind) VALUES (?,?,?,?,?, 'replace')",
                                (me["word_id"], me["zh"], other["term"], other["zh"], sid))
                    added += 1
    con.commit()
    print("同组两两补 replace 边 %d 条" % added)

    # 4) word_synonyms 里指向词组的死链，补反向边
    mirror = 0
    for r in con.execute("SELECT s.id, s.word_id, s.meaning, s.syn_word, s.syn_meaning, s.sense_id, "
                         "s.kind, w.word FROM word_synonyms s JOIN words w ON w.id=s.word_id").fetchall():
        tgt = con.execute("SELECT id FROM words WHERE word=? COLLATE NOCASE",
                          (norm(r["syn_word"]),)).fetchone()
        if not tgt:
            continue
        tsense = con.execute("SELECT id, meaning FROM word_senses WHERE word_id=? ORDER BY sense_no LIMIT 1",
                             (tgt["id"],)).fetchone()
        if not tsense:
            continue
        ex = con.execute("SELECT 1 FROM word_synonyms WHERE word_id=? AND lower(syn_word)=lower(?)",
                         (tgt["id"], r["word"])).fetchone()
        if ex:
            continue
        con.execute("INSERT INTO word_synonyms(word_id, meaning, syn_word, syn_meaning, sense_id, kind) "
                    "VALUES (?,?,?,?,?,?)",
                    (tgt["id"], tsense["meaning"], r["word"], norm(r["syn_meaning"]) or r["meaning"],
                     tsense["id"], r["kind"]))
        mirror += 1
    con.commit()
    print("补反向边 %d 条" % mirror)

    n_ph = con.execute("SELECT COUNT(*) FROM words WHERE source='phrase'").fetchone()[0]
    n_emp = con.execute("SELECT COUNT(*) FROM words WHERE source='phrase' AND TRIM(COALESCE(phonetic,''))=''").fetchone()[0]
    print("词条总数 %d，其中词组 %d 个（%d 个没音标）" % (
        con.execute("SELECT COUNT(*) FROM words").fetchone()[0], n_ph, n_emp))
    return 0


if __name__ == "__main__":
    sys.exit(main())