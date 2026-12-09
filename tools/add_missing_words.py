# -*- coding: utf-8 -*-
"""把形近组里"有词条、没录入词库"的那批词，用朗文自动补全后入库。

背景：similar_words 里有十几个成员的 word_id 是空的（ensue、skeptical、afflict 这些），
因为资料里出现了、词库里却没有对应词条。形近卡片照常显示它们，但点进去要先联网补词。
这个脚本走项目自己的两个接口把它补齐：/api/def/<word> 取释义，POST /api/word 落库。

补完要再跑一次 tools/merge_similar.py，让这些成员接上 word_id。

用法：
    python tools/add_missing_words.py --dry
    python tools/add_missing_words.py
"""
import argparse
import http.cookiejar
import json
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:5001"
USER = ("26101720725", "26101720725")

# 每个词都和库里已有的词组成形近对，补进来才有意义
WORDS = [
    "ensue",      # ensure / insure / assure / endure / ensue
    "skeptical",  # sceptical / skeptical 英美拼写
    "afflict",    # afflict / inflict
    "intent",     # intend / intent / invent
    "wreath",     # wealth / health / wreath
    "scared",     # sacred / scared
    "lessen",     # lessen / lesson / loosen
    "relatively",  # relatively / relativity
    "zealous",    # jealous / zealous
    "weaken",     # waken / weaken
    "inquire",    # inquire / require / acquire
    "uncertain",  # ascertain / uncertain
    "reside",     # preside / precise / reside
    "intensify",  # intensify / intensity
    "canon",      # canal / cannon / canoe / canon
    "flutter",    # flatter / flutter
    "adept",      # adapt / adopt / adept
]


def opener():
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    data = urllib.parse.urlencode({"username": USER[0], "password": USER[1]}).encode()
    op.open(BASE + "/login", data, timeout=15)
    return op


def get_json(op, path, timeout=30):
    with op.open(BASE + path, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def post_json(op, path, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=body,
                                 headers={"Content-Type": "application/json"})
    with op.open(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="只查朗文有没有这个词条，不写库")
    args = ap.parse_args()

    op = opener()
    added, existed, empty, failed = [], [], [], []

    for w in WORDS:
        try:
            j = get_json(op, "/api/def/" + urllib.parse.quote(w))
        except Exception as e:
            failed.append((w, "查询失败 " + str(e)))
            continue
        senses = j.get("senses") or []
        if not senses:
            empty.append(w)
            print(f"  {w:12s} 朗文没收录，跳过")
            continue
        if args.dry:
            print(f"  {w:12s} 可补：{len(senses)} 义项 · {senses[0].get('def', '')[:40]}")
            continue
        payload = {
            "word": w,
            "phonetic": j.get("phon") or "",
            "pos": senses[0].get("pos") or "",
            "meaning": senses[0].get("def") or "",
            "level": "考研",
            "example": (senses[0].get("examples") or [""])[0],
            "example_zh": "",
            "senses": [{"sense_no": i + 1, "pos": s.get("pos") or "",
                        "meaning": s.get("def") or "",
                        "example": (s.get("examples") or [""])[0], "example_zh": ""}
                       for i, s in enumerate(senses)],
            "synonyms": [], "collocations": [],
        }
        try:
            res = post_json(op, "/api/word", payload)
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "ignore")
            if e.code == 409:
                existed.append(w)
                print(f"  {w:12s} 已在词库")
            else:
                failed.append((w, f"HTTP {e.code} {detail[:60]}"))
            continue
        except Exception as e:
            failed.append((w, "写入失败 " + str(e)))
            continue
        added.append(w)
        print(f"  {w:12s} 已入库 id={res.get('id')} · {len(senses)} 义项")

    print(f"\n新增 {len(added)} 个：{', '.join(added) if added else '—'}")
    if existed:
        print(f"已存在 {len(existed)} 个：{', '.join(existed)}")
    if empty:
        print(f"词典无词条 {len(empty)} 个：{', '.join(empty)}")
    if failed:
        print(f"失败 {len(failed)} 个：" + "；".join(f"{w}({r})" for w, r in failed))
    if added and not args.dry:
        print("\n记得再跑一次 tools/merge_similar.py，把形的 word_id 接上")


if __name__ == "__main__":
    main()