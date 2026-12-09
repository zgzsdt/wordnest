# -*- coding: utf-8 -*-
"""补考研话题里"文章一出现就该认识、但库里没有"的那批词。

第一批做完 theme 标签后发现 26 个话题核心词根本不在库（emission、ecosystem、
referendum、pandemic、encryption…），点主题进去也看不到它们，所以先用项目自己的
/api/def/<word>（朗文）拉音标和义项，再 POST /api/word 落库。

补完必须重跑 tools/build_themes.py，OVERRIDE 表里这些词才会打上主题。

用法：
    .venv\\Scripts\\python.exe tools\\add_theme_words.py --dry
    .venv\\Scripts\\python.exe tools\\add_theme_words.py
"""
import argparse
import http.cookiejar
import json
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:5001"
USER = ("26101720725", "26101720725")

WORDS = [
    # 政治与外交
    "diplomat", "referendum", "legislator", "sovereignty", "amendment", "impeachment",
    # 医学与健康
    "diagnosis", "infection", "pandemic",
    # 科技与人工智能
    "server", "browser", "encryption", "cyber", "sensor", "neural",
    # 金融与经济
    "merger", "bankruptcy",
    # 旅游与文化
    "cuisine", "itinerary", "souvenir", "landmark", "tourism",
    # 天文与自然 / 环境
    "emission", "ecosystem", "extinction", "sustainable", "renewable",
]


def opener():
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    data = urllib.parse.urlencode({"username": USER[0], "password": USER[1]}).encode()
    op.open(BASE + "/login", data, timeout=15)
    return op


def get_json(op, path, timeout=40):
    with op.open(BASE + path, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def post_json(op, path, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=body,
                                 headers={"Content-Type": "application/json"})
    with op.open(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    op = opener()
    added, existed, empty, failed = [], [], [], []

    for w in WORDS:
        try:
            j = get_json(op, "/api/def/" + urllib.parse.quote(w))
        except Exception as e:
            failed.append((w, "查询失败 " + str(e)))
            print(f"  {w:14s} 查询失败 {e}")
            continue
        senses = j.get("senses") or []
        if not senses:
            empty.append(w)
            print(f"  {w:14s} 朗文没收录，跳过")
            continue
        if args.dry:
            print(f"  {w:14s} 可补 {len(senses)} 义项 · {senses[0].get('def', '')[:44]}")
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
            if e.code == 409:
                existed.append(w)
                print(f"  {w:14s} 已在词库")
            else:
                failed.append((w, f"HTTP {e.code}"))
            continue
        except Exception as e:
            failed.append((w, "写入失败 " + str(e)))
            continue
        added.append(w)
        print(f"  {w:14s} 已入库 id={res.get('id')} · {len(senses)} 义项")

    print(f"\n新增 {len(added)} 个：{', '.join(added) if added else '—'}")
    if existed:
        print(f"已存在 {len(existed)}：{', '.join(existed)}")
    if empty:
        print(f"朗文无收录 {len(empty)}：{', '.join(empty)}")
    if failed:
        print(f"失败 {len(failed)}：{failed}")
    print("\n下一步：重跑 tools/build_themes.py 给新词打主题")


if __name__ == "__main__":
    main()