# -*- coding: utf-8 -*-
"""把阅读替换表里"有词条、词库没收录"的单词补进词库。

背景：reading_synonyms 一共 786 条，其中 46 条 word_id 是空的。逐条查过之后分两类：
  · 30 多条是短语（go up / put off / a host of …），词库里本来就不建短语词条，留空是对的；
  · 剩下 9 个是真单词，词库漏收，导致页面上点了复制原文、进不了词群图：
      美式/英式拼写各漏一个   center（库里只有 centre）、favourable（库里只有 favorable）
      普通词漏收             meaningful、primarily、strategic、upside、trade-off
      缩写                   UN（手写页写作 UNA）
      词形                   bought（库里只有 buy，改挂 buy 不新建词条）
这个脚本补前 8 个，走项目自己的 POST /api/word，释义按考研常考义手写中文（不走朗文英英），
音标走 /api/def 取。跑完要再跑一次 tools/import_reading_syn.py，让替换表的 word_id 接上。

用法：
    python tools/add_reading_words.py --dry
    python tools/add_reading_words.py
"""
import argparse
import http.cookiejar
import json
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:5001"
USER = ("26101720725", "26101720725")

# word, 语义主题(pos), 中文释义, 例句, 例句中文
WORDS = [
    ("center", "空间、位置与距离", "中心、中央（美式拼写）",
     "the center of the city", "市中心"),
    ("favourable", "优点、美德与正面评价", "有利的、赞同的（英式拼写）",
     "a favourable impression", "好印象"),
    ("meaningful", "重要性、必要性与价值评价", "有意义的、意味深长的",
     "a meaningful life", "有意义的人生"),
    ("primarily", "副词(方式/时间/程度)", "主要地、首要地",
     "The course is primarily for beginners.", "这门课主要面向初学者。"),
    ("strategic", "目的、计划与方法", "战略的、战略上重要的",
     "a strategic decision", "战略决策"),
    ("upside", "优点、美德与正面评价", "好处、有利的一面",
     "the upside of the plan", "这个计划的好处"),
    ("trade-off", "目的、计划与方法", "权衡、取舍",
     "a trade-off between speed and accuracy", "速度与准确性之间的取舍"),
    ("UN", "外交、国际关系与条约", "联合国（缩写）",
     "the UN Security Council", "联合国安理会"),
]

# 朗文没有 trade-off 的名词音标（它只收 trade off 动词短语），手工补
PHON_FALLBACK = {"trade-off": "/ˈtreɪd ɒf/"}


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
    ap.add_argument("--dry", action="store_true", help="只打印要写什么，不落库")
    args = ap.parse_args()

    op = opener()
    added, existed, failed = [], [], []

    for word, pos, meaning, example, example_zh in WORDS:
        try:
            j = get_json(op, "/api/def/" + urllib.parse.quote(word))
            phon = j.get("phon") or ""
        except Exception:
            phon = ""
        phon = phon or PHON_FALLBACK.get(word, "")

        if args.dry:
            print(f"  {word:12s} {phon:18s} {pos} · {meaning}")
            continue

        payload = {
            "word": word,
            "phonetic": phon,
            "pos": pos,
            "meaning": meaning,
            "level": "考研",
            "example": example,
            "example_zh": example_zh,
            "senses": [{"sense_no": 1, "pos": pos, "meaning": meaning,
                        "example": example, "example_zh": example_zh}],
            "synonyms": [], "collocations": [],
        }
        try:
            res = post_json(op, "/api/word", payload)
        except urllib.error.HTTPError as e:
            if e.code == 409:
                existed.append(word)
                print(f"  {word:12s} 已在词库")
            else:
                failed.append((word, f"HTTP {e.code}"))
                print(f"  {word:12s} 失败 HTTP {e.code}")
            continue
        except Exception as e:
            failed.append((word, str(e)))
            print(f"  {word:12s} 失败 {e}")
            continue
        added.append(word)
        print(f"  {word:12s} 已入库 id={res.get('id')} · {phon} · {meaning}")

    print(f"\n新增 {len(added)} 个：{', '.join(added) if added else '—'}")
    if existed:
        print(f"已存在 {len(existed)} 个：{', '.join(existed)}")
    if failed:
        print("失败：" + "；".join(f"{w}({r})" for w, r in failed))
    if added and not args.dry:
        print("接着跑 tools/import_reading_syn.py，把替换表的 word_id 接上")


if __name__ == "__main__":
    main()