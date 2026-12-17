# -*- coding: utf-8 -*-
"""生成大话题按 pos 细分的方案表（不改库）。
子话题命名：父话题·pos；标记是否小类（<10 词）。"""
import sqlite3, csv
from collections import defaultdict, Counter
c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row
BIG = ["人物与传记", "社会与发展", "旅游与文化", "科技与人工智能", "人文与社会思想", "医学与健康", "政治与外交"]

plan = []
for topic in BIG:
    rows = c.execute("SELECT word, pos FROM words WHERE ','||theme||',' LIKE ?",
                     ("%,"+topic+",%",)).fetchall()
    cnt = Counter((r["pos"] or "(未标注)") for r in rows)
    for pos, n in cnt.most_common():
        child = f"{topic}·{pos}"
        plan.append({"父话题": topic, "子话题": child, "pos": pos, "词数": n,
                     "是否小类": "是" if n < 10 else "否"})

with open("tools/_split_plan.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=["父话题", "子话题", "pos", "词数", "是否小类"])
    w.writeheader(); w.writerows(plan)

for topic in BIG:
    rs = [p for p in plan if p["父话题"] == topic]
    print(f"\n{topic}：{len(rs)} 个子话题，共 {sum(p['词数'] for p in rs)} 词")
    for p in rs:
        flag = " (小)" if p["是否小类"] == "是" else ""
        print(f"   {p['词数']:>3}  {p['子话题']}{flag}")
print("\n子话题总数:", len(plan), " 小类(<10):", sum(1 for p in plan if p['是否小类']=='是'))
