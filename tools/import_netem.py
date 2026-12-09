# -*- coding: utf-8 -*-
"""把《2024考研英语大纲词汇表》5530 词导入 words.db
数据源: exam-data/NETEMVocabulary (netem_full_list.json, CC BY-NC-SA 4.0)
策略: 按 word 幂等。已有词（含 20 个全维度种子词）一律跳过不覆盖；
      新词写入 words + word_senses（义项1=大纲释义），freq/source 记录词频与来源。"""
import json, io, sqlite3, os

BASE = r'C:\Users\27916\Desktop\求职\第一个项目——英语单词'
conn = sqlite3.connect(os.path.join(BASE, "words.db"))

# 加列（幂等）
cols = [r[1] for r in conn.execute("PRAGMA table_info(words)")]
if "freq" not in cols:
    conn.execute("ALTER TABLE words ADD COLUMN freq INTEGER DEFAULT 0")
if "source" not in cols:
    conn.execute("ALTER TABLE words ADD COLUMN source TEXT DEFAULT ''")
conn.commit()

data = json.load(io.open(os.path.join(BASE, "netem_full_list.json"), encoding="utf-8"))
rows = data.get("5530考研词汇词频排序表") or []
print("源数据条数:", len(rows))

inserted = skipped = bad = 0
for r in rows:
    w = (r.get("单词") or "").strip().lower()
    if not w or not w.replace("'", "").replace("-", "").isalpha():
        bad += 1
        continue
    if conn.execute("SELECT 1 FROM words WHERE lower(word)=?", (w,)).fetchone():
        skipped += 1
        continue
    phon = (r.get("英式音标") or "").strip()
    mean = (r.get("释义") or "").strip()
    ex = (r.get("例句") or "").strip()
    exzh = (r.get("例句翻译") or "").strip()
    pos = (r.get("分类名称") or "").strip()
    freq = r.get("词频") or 0
    cur = conn.execute(
        "INSERT INTO words (word, phonetic, pos, meaning, example, example_zh, freq, source, created_by) "
        "VALUES (?,?,?,?,?,?,?,?,NULL)",
        (w, phon, pos, mean, ex, exzh, freq, "netem2024"))
    wid = cur.lastrowid
    conn.execute(
        "INSERT INTO word_senses (word_id, sense_no, pos, meaning, example, example_zh) "
        "VALUES (?,1,?,?,?,?)",
        (wid, pos, mean, ex, exzh))
    inserted += 1

conn.commit()
total = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]
print("新增 %d 词，跳过已有 %d 词，无效 %d 条；库中总数 %d" % (inserted, skipped, bad, total))

# 抽查
for w in ("abandon", "access", "acquisition", "acrobat", "acre", "greedy", "accent"):
    r = conn.execute("SELECT id, word, freq, source FROM words WHERE lower(word)=?", (w,)).fetchone()
    print("抽查:", r)
conn.close()
