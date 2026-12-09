# -*- coding: utf-8 -*-
"""给 add_theme_words.py 补进来的那批话题词换中文释义。

朗文接口返回的是英文原文，直接当 meaning 会让词群图上的义项变成
"a gas or other substance that is sent into the air" 这种长句，图上被截成
"a gas or other…"。这里按 sense_no 顺序换成中文，英文原文不丢（留在 defs 表里）。

用法：
    .venv\\Scripts\\python.exe tools\\fix_theme_meanings.py --dry
    .venv\\Scripts\\python.exe tools\\fix_theme_meanings.py
"""
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "words.db")
DRY = "--dry" in sys.argv

# 词 -> 按 sense_no 顺序的中文义项
ZH = {
    "diplomat": ["外交官；外交家", "善于交际的人"],
    "referendum": ["全民公投；公民投票"],
    "legislator": ["立法者；议员"],
    "sovereignty": ["主权；统治权", "自治权；独立国"],
    "amendment": ["修正；修正案"],
    "impeachment": ["弹劾（公职人员）；控告", "质疑；指摘"],
    "diagnosis": ["诊断；诊断结论"],
    "infection": ["感染；传染病", "传染；影响"],
    "pandemic": ["大流行病；全球性传染病"],
    "server": ["服务器（网络主控计算机）", "服务员；侍者"],
    "browser": ["浏览器", "浏览者；翻阅者"],
    "encryption": ["加密；编码", "加密术；密文"],
    "cyber": ["（前缀）与计算机、网络有关的"],
    "sensor": ["传感器；感应器"],
    "neural": ["神经的；神经系统的"],
    "merger": ["（公司）合并；并购", "合并；结合"],
    "bankruptcy": ["破产；无力偿债", "（品质）极度缺乏"],
    "cuisine": ["菜肴；烹饪风格", "（餐厅的）饭菜"],
    "itinerary": ["行程；旅行路线"],
    "souvenir": ["纪念品；纪念物"],
    "landmark": ["地标；标志性建筑", "里程碑；重大事件", "（协议等）重要的"],
    "emission": ["排放；排放物", "散发；发出"],
    "ecosystem": ["生态系统"],
    "extinction": ["灭绝；消亡", "（火）熄灭"],
    "sustainable": ["可持续的（不破坏环境）", "能长期维持的"],
    "renewable": ["可再生的（能源）", "（合同、协议）可续期的"],
    "tourism": ["旅游业；观光", "旅游；观光活动"],
}


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    miss, warn, done = [], [], 0

    for w, zh in ZH.items():
        row = conn.execute("SELECT id, meaning FROM words WHERE lower(word)=?", (w,)).fetchone()
        if not row:
            miss.append(w)
            continue
        senses = conn.execute(
            "SELECT id, sense_no FROM word_senses WHERE word_id=? ORDER BY sense_no, id",
            (row["id"],)).fetchall()
        if not senses:
            warn.append(f"{w} 没有义项")
            continue
        if len(senses) != len(zh):
            warn.append(f"{w} 库里有 {len(senses)} 个义项，中文给 {len(zh)} 个（多出的删除，图上最多画 6 个）")
        if DRY:
            print(f"  {w:14s} {len(senses)} 义项 -> {zh[0]}")
            continue
        for i, s in enumerate(senses):
            if i < len(zh):
                conn.execute("UPDATE word_senses SET meaning=? WHERE id=?", (zh[i], s["id"]))
        # 朗文多出来的边缘义项（如 server 的"分餐勺""发球者"）直接删掉，考研用不上
        for s in senses[len(zh):]:
            conn.execute("DELETE FROM word_synonyms WHERE sense_id=?", (s["id"],))
            conn.execute("DELETE FROM word_senses WHERE id=?", (s["id"],))
        conn.execute("UPDATE words SET meaning=? WHERE id=?", (zh[0], row["id"]))
        done += 1

    if not DRY:
        conn.commit()
    print(f"\n{'（dry）' if DRY else '已改'} {done} 个词")
    if miss:
        print("不在库：", ", ".join(miss))
    if warn:
        print("提示：")
        for x in warn:
            print("  -", x)

    # 复查：还有没有残留纯英文释义（Chinese 字符为 0 的义项）
    rows = conn.execute(
        "SELECT w.word, s.meaning FROM word_senses s JOIN words w ON w.id=s.word_id "
        "WHERE s.meaning NOT GLOB '*[一-龥]*' ORDER BY w.word").fetchall()
    print(f"\n仍无中文的义项：{len(rows)} 条")
    for r in rows[:15]:
        print(f"  {r['word']}: {r['meaning'][:60]}")
    conn.close()


if __name__ == "__main__":
    main()