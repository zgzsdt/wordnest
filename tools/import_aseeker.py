# -*- coding: utf-8 -*-
"""补充导入：考研真题高频词汇表(2010-2026) 的 TOP500 高频词（含超纲词，如 acrobat）
数据源: study.aseeker.bio 公开词表（kaoyan_words.json, fetch_kaoyan_words.py 抓取）
策略: 按 word 幂等，已有词跳过。"""
import json, io, sqlite3, os

BASE = r'C:\Users\27916\Desktop\求职\第一个项目——英语单词'
conn = sqlite3.connect(os.path.join(BASE, "words.db"))

rows = json.load(io.open(os.path.join(BASE, "kaoyan_words.json"), encoding="utf-8"))
print("补充词表条数:", len(rows))

inserted = skipped = 0
for r in rows:
    w = r["w"].strip().lower()
    if not w:
        continue
    if conn.execute("SELECT 1 FROM words WHERE lower(word)=?", (w,)).fetchone():
        skipped += 1
        continue
    phon = r.get("phon", "").strip()
    mean = r.get("mean", "").strip()
    freq = int(r.get("freq") or 0)
    cur = conn.execute(
        "INSERT INTO words (word, phonetic, pos, meaning, example, example_zh, freq, source, created_by) "
        "VALUES (?,?,?,?,?,?,?,?,NULL)",
        (w, phon, "", mean, "", "", freq, "aseeker-top500"))
    wid = cur.lastrowid
    conn.execute(
        "INSERT INTO word_senses (word_id, sense_no, pos, meaning, example, example_zh) "
        "VALUES (?,1,'',?,?,?)", (wid, mean, "", ""))
    inserted += 1

conn.commit()
total = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]
print("补充新增 %d 词，跳过 %d 词；库中总数 %d" % (inserted, skipped, total))
for w in ("acrobat", "acquisition", "acre", "accent", "access"):
    r = conn.execute("SELECT id, word, freq, source FROM words WHERE lower(word)=?", (w,)).fetchone()
    print("抽查:", r)
conn.close()
