# -*- coding: utf-8 -*-
"""统计 LDOCE 在线词典 browse 各字母词条数（个人学习用途，温和抓取）"""
import urllib.request, re, time

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                     "AppleWebKit/537.36 Chrome/120.0 Safari/537.36"}

def get(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "ignore")

total = 0
rows = []
for ch in "abcdefghijklmnopqrstuvwxyz":
    try:
        h = get("https://www.ldoceonline.com/browse/english/%s/" % ch)
        entries = set(re.findall(
            r'href="https://www\.ldoceonline\.com/dictionary/([a-zA-Z\'\-\. ]+?)(?:__\d+)?"',
            h))
        words = set(w.strip().lower().split("__")[0] for w in entries)
        # 去重复词头
        n = len(words)
        total += n
        rows.append((ch, n))
        print("%s: %d" % (ch, n), flush=True)
    except Exception as e:
        print("%s: 失败 %s" % (ch, e), flush=True)
    time.sleep(0.6)

print("== 合计词条(词头去重):", total, flush=True)
for ch, n in rows:
    print("%s=%d" % (ch, n), end="  ", flush=True)
