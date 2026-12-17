# -*- coding: utf-8 -*-
"""给没有音标的词补音标：先查有道 jsonapi（能查变形词，points / asked 这种也行），
查不到再试朗文。查不到就留空，不瞎编。

用法：python tools/fill_phonetic_youdao.py [--dry]
"""
import argparse
import json
import os
import sqlite3
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")
sys.path.insert(0, ROOT)


def youdao_phon(w):
    u = "https://dict.youdao.com/jsonapi?q=" + urllib.parse.quote(w)
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    d = json.load(urllib.request.urlopen(req, timeout=10))

    def walk(o):
        if isinstance(o, dict):
            if o.get("ukphone") or o.get("usphone"):
                return o
            for v in o.values():
                r = walk(v)
                if r:
                    return r
        elif isinstance(o, list):
            for v in o:
                r = walk(v)
                if r:
                    return r
        return None

    hit = walk(d) or {}
    return (hit.get("ukphone") or hit.get("usphone") or "").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    todo = con.execute("SELECT id, word FROM words WHERE TRIM(COALESCE(phonetic,''))='' "
                       "ORDER BY word").fetchall()
    print("没有音标的词 %d 个" % len(todo))
    if not todo:
        return 0

    ok, fail = 0, []
    for r in todo:
        w = r["word"]
        phon = ""
        try:
            phon = youdao_phon(w)
        except Exception:
            phon = ""
        if not phon and " " not in w:
            try:
                import ldoce
                phon = ((ldoce.lookup(w, timeout=6) or {}).get("phon") or "").strip()
            except Exception:
                phon = ""
        if phon:
            phon = phon if phon.startswith("/") else "/%s/" % phon
            print("  %-14s %s" % (w, phon))
            if not args.dry:
                con.execute("UPDATE words SET phonetic=? WHERE id=?", (phon, r["id"]))
            ok += 1
        else:
            fail.append(w)
        time.sleep(0.15)

    if not args.dry:
        con.commit()
    left = con.execute("SELECT COUNT(*) FROM words WHERE TRIM(COALESCE(phonetic,''))=''").fetchone()[0]
    print("补上 %d 个，查不到 %d 个，库里仍空 %d 个" % (ok, len(fail), left))
    if fail:
        print("  查不到：", ", ".join(fail))
    return 0


if __name__ == "__main__":
    sys.exit(main())