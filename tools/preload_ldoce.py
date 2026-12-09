# -*- coding: utf-8 -*-
"""预热：把词库中已有单词的朗文英英释义批量缓存进 word_defs（个人学习用途）"""
import sys, os, time, sqlite3, json

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import ldoce
from app import init_db

init_db()          # 确保表结构齐全
DB = os.path.join(BASE, "words.db")
conn = sqlite3.connect(DB)
words = [r[0] for r in conn.execute(
    "SELECT DISTINCT word FROM words ORDER BY id").fetchall()]
done = 0
for w in words:
    if conn.execute("SELECT 1 FROM word_defs WHERE word=?", (w,)).fetchone():
        continue
    r = None
    for attempt in range(3):   # 网络/解析失败重试 2 次
        try:
            r = ldoce.lookup(w)
            break
        except Exception as e:
            print("抓取异常:", w, e, "第%d次" % (attempt+1))
            time.sleep(2)
    if r and r.get("senses"):
        for attempt in range(5):   # 数据库锁重试
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO word_defs(word,data,cached_at) "
                    "VALUES (?,?,datetime('now','localtime'))",
                    (w, json.dumps(r, ensure_ascii=False)))
                conn.commit()
                done += 1
                break
            except sqlite3.OperationalError:
                time.sleep(1)
        if done and done % 20 == 0:
            print("进度: 已缓存 %d 词" % done, flush=True)
    time.sleep(1.0)   # 温和请求间隔
conn.close()
print("本次新增缓存 %d 个，共处理 %d 词" % (done, len(words)))
