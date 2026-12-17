# -*- coding: utf-8 -*-
"""话题归类复核清单：A 明确建议挪出 / B 建议补挂 / C 两可待口径 / D 误报保留。
结论基于 words.meaning + word_senses 主义项；生成 tools/_theme_review.csv 供确认。"""
import sqlite3, csv

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

# id -> (档位, 建议动作, 备注)
A = {  # 明确错挂：从现话题挪到目标话题
    1129: ("A", "挪到 天气与气候", "冰/结冰，与科技无关"),
    2056: ("A", "挪到 植物与植被", "木头、森林"),
    3378: ("A", "挪到 植物与植被", "圆木、原木"),
    3409: ("A", "挪到 植物与植被", "木制的"),
    2723: ("A", "挪到 植物与植被", "棉花（作物）"),
    5352: ("A", "挪到 动物与昆虫", "羊毛（动物产品）"),
    3036: ("A", "挪到 天文与宇宙", "外星人"),
    4748: ("A", "挪到 医学与健康", "冠状病毒（疾病）"),
}
B = {  # 建议补挂：现话题保留，再加目标话题
    3772: ("B", "补挂 天文与宇宙", "宇宙飞船，科技保留"),
    1637: ("B", "补挂 政治与外交", "官员、军官，人物保留"),
    1603: ("B", "补挂 政治与外交", "管理、政府，金融保留"),
    431:  ("B", "补挂 政治与外交", "法律、法则，社会保留"),
    969:  ("B", "补挂 政治与外交", "法律的，社会保留"),
    2138: ("B", "补挂 历史与文化", "历史学家"),
}
# C 两可：食材/作物/畜牧动物，归类取决于话题口径，列给用户定
C_IDS = [2408, 2928, 3471, 4965, 5310, 2098, 4551, 5171,
         1951, 3077, 4792, 4986,
         2426, 3143, 3255, 3469, 3457, 3871, 4819, 5167, 5168, 5189, 3641, 3567,
         3716, 5717, 5203, 3158, 4445, 607, 1416, 1608, 3975, 2496, 2610, 2683, 4686, 6141, 5698]
D_IDS = [302, 306, 1049, 4585, 2414, 3658, 4363, 3554, 5177, 5192, 5976, 5533, 644, 1046]

def row(w):
    return {"id": w["id"], "word": w["word"], "meaning": (w["meaning"] or ""),
            "theme": w["theme"]}

with open("tools/_theme_review.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["档位", "id", "word", "义项", "现挂话题", "建议动作", "备注"])
    for grp, ids, default in [("A", A, None), ("B", B, None)]:
        for wid, (g, act, note) in {**A, **B}.items():
            if g != grp: continue
            r = c.execute("SELECT * FROM words WHERE id=?", (wid,)).fetchone()
            w.writerow([g, wid, r["word"], r["meaning"], r["theme"], act, note])
    for wid in C_IDS:
        r = c.execute("SELECT * FROM words WHERE id=?", (wid,)).fetchone()
        if r: w.writerow(["C", wid, r["word"], r["meaning"], r["theme"], "待口径确认", "食材/作物/畜牧/两可"])
    for wid in D_IDS:
        r = c.execute("SELECT * FROM words WHERE id=?", (wid,)).fetchone()
        if r: w.writerow(["D", wid, r["word"], r["meaning"], r["theme"], "保留", "规则误报，不调整"])

# 统计
print("A 明确挪出:", len(A))
print("B 建议补挂:", len(B))
print("C 两可待定:", len(C_IDS))
print("D 误报保留:", len(D_IDS))
