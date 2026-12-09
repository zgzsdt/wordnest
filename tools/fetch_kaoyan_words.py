# -*- coding: utf-8 -*-
"""抓取考研真题高频词汇表(2010-2026, study.aseeker.bio)并解析成 JSON
来源页: https://study.aseeker.bio/english/words/ （8588 词典词, 含音标/释义/词频）"""
import re, json, io, urllib.request

URL = "https://study.aseeker.bio/english/words/"
req = urllib.request.Request(URL, headers={
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
})
html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "ignore")
print("页面字节数:", len(html))

# 按 <tr> 分块
trs = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
print("tr 数量:", len(trs))

rows = []
for tr in trs:
    tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
    if len(tds) < 5:
        continue
    # 第一列: <a href="...">word</a> 取词
    mw = re.search(r'<a[^>]*>([^<]+)</a>', tds[0])
    if not mw:
        continue
    w = mw.group(1).strip().lower()
    if not re.fullmatch(r"[a-z][a-z'\-]{2,}", w):
        continue          # 只留 3 字母以上的纯字母词
    phon = re.sub(r"<[^>]+>", "", tds[1]).strip()
    mean = re.sub(r"<[^>]+>", "", tds[2]).strip()
    freq = re.sub(r"<[^>]+>", "", tds[3]).strip()
    if not mean:
        continue
    rows.append({"w": w, "phon": phon, "mean": mean, "freq": freq})

print("清洗后词条数:", len(rows))

# 去重（保留首次出现，即词频最高的一条）
seen = set()
uniq = []
for r in rows:
    if r["w"] in seen:
        continue
    seen.add(r["w"])
    uniq.append(r)
print("去重后词条数:", len(uniq))

out = r"C:\Users\27916\Desktop\求职\第一个项目——英语单词\kaoyan_words.json"
io.open(out, "w", encoding="utf-8").write(json.dumps(uniq, ensure_ascii=False, indent=0))
print("已写出:", out)

# 字母分布预览
from collections import Counter
c = Counter(r["w"][0] for r in uniq)
print("首字母分布:", dict(sorted(c.items())))
print("前3条:", uniq[:3])
print("末3条:", uniq[-3:])
