# -*- coding: utf-8 -*-
"""导出全库已挂话题词表，并按话题强信号词粗筛「疑似错挂」候选。
输出：tools/_theme_audit.csv（全量）+ 控制台疑似清单。"""
import sqlite3, csv, re
from collections import defaultdict

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

# 各话题强信号（尽量用词组，减少单字歧义；义项命中即强指向该话题）
SIGNAL = {
    "动物与昆虫": ["兽", "鸟类", "昆虫", "鱼类", "熊", "狼", "虎", "兔", "蛇", "老鼠", "蝴蝶", "蜜蜂", "苍蝇", "蚂蚁", "鹿", "猴子", "母牛", "绵羊", "马匹", "猪", "狗", "猫", "鸭", "鹅", "鸡", "青蛙", "鳄鱼", "鲸", "鲨鱼", "牛", "羊", "火鸡", "小鸡", "鸟", "虫", "鱼"],
    "植物与植被": ["树木", "草", "花", "叶子", "树根", "木头", "森林", "藤", "稻谷", "小麦", "树苗", "树枝", "灌木", "棉花", "梨树", "马铃薯", "稻", "树木", "原木", "木制"],
    "医学与健康": ["疾病", "医疗", "药物", "症状", "疼痛", "血液", "心脏", "肺部", "骨骼", "免疫", "癌症", "治疗", "诊断", "受伤", "大脑", "眼睛", "牙齿", "喉咙", "胃部", "肝脏", "肾脏", "健康", "病毒", "疫苗", "血压", "肌肉", "皮肤", "感染", "外科", "处方", "疗法", "死去", "麻木"],
    "地理与地貌": ["山脉", "河流", "海洋", "岛屿", "湖泊", "沙漠", "平原", "盆地", "峡谷", "海岸", "陆地", "山谷", "溪水", "风景"],
    "天气与气候": ["下雨", "下雪", "刮风", "雷电", "霜冻", "雾", "晴天", "寒冷", "温暖", "气候", "气温", "结冰", "冰雹", "潮水", "潮流"],
    "天文与宇宙": ["星星", "宇宙", "行星", "银河", "轨道", "月球", "卫星", "彗星", "星系", "外星人"],
    "金融与经济": ["金钱", "硬币", "税款", "债务", "股票", "股息", "利息", "薪水", "账本", "资本", "经济", "贸易", "价格", "银行", "贷款", "预算", "收入", "利润", "费用", "花费", "开销", "专利", "银"],
    "政治与外交": ["政府", "政策", "法律", "选举", "外交", "条约", "战争", "国务", "政党", "民主", "宪法", "议会", "官员", "统治", "政治家", "政治", "海军", "军官", "统治者"],
    "历史与文化": ["历史", "古代", "朝代", "文明", "习俗", "传统", "古迹", "考古", "王朝", "历史学家", "古典"],
    "生态与环境": ["环境", "污染", "生态", "保护", "自然", "资源", "环保", "栖息地"],
}

rows = c.execute("SELECT id, word, phonetic, pos, meaning, theme FROM words WHERE COALESCE(theme,'')<>'' ORDER BY id").fetchall()
out = []
suspect = []
for r in rows:
    themes = [p for p in r["theme"].split(",") if p]
    meaning = (r["meaning"] or "")
    out.append({"id": r["id"], "word": r["word"], "pos": r["pos"] or "",
                "meaning": meaning, "theme": r["theme"], "split": "/".join(themes)})
    # 找义项强命中、但当前话题里没有的话题
    hit = [t for t, kws in SIGNAL.items() if any(k in meaning for k in kws)]
    missing = [t for t in hit if t not in themes]
    if missing:
        suspect.append((r["id"], r["word"], meaning, themes, missing))

with open("tools/_theme_audit.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=["id", "word", "pos", "meaning", "theme", "split"])
    w.writeheader()
    w.writerows(out)

with open("tools/_theme_suspect.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["id", "word", "meaning", "现挂话题", "疑似话题", "命中信号"])
    for sid, word, mean, themes, miss in suspect:
        # 记录命中的信号词
        sig = []
        for t, kws in SIGNAL.items():
            if t in miss:
                sig += [k for k in kws if k in mean]
        w.writerow([sid, word, mean, "/".join(themes), "/".join(miss), "、".join(sig)])

print("已挂话题总数:", len(out))
print("疑似冲突候选:", len(suspect))
