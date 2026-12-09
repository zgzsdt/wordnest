# -*- coding: utf-8 -*-
"""并发版朗文预热：3 线程 + 8s 超时，断点续跑，每 30 词打印进度（个人学习用途）"""
import sys, os, time, sqlite3, json
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import ldoce
from app import init_db

init_db()
DB = os.path.join(BASE, "words.db")
conn = sqlite3.connect(DB, timeout=30)
words = [r[0] for r in conn.execute(
    "SELECT DISTINCT word FROM words ORDER BY id").fetchall()]
todo = []
for w in words:
    row = conn.execute("SELECT data FROM word_defs WHERE word=?", (w,)).fetchone()
    # 无缓存，或缓存缺常用度字段（旧解析器产物），都重抓
    if not row or '"freqs"' not in (row[0] or ""):
        todo.append(w)
if len(sys.argv) > 1:
    todo = todo[:int(sys.argv[1])]
print("总词数 %d，待抓 %d" % (len(words), len(todo)), flush=True)

def fetch_one(w):
    r = None
    for attempt in range(2):
        try:
            r = ldoce.lookup(w, timeout=8)
            break
        except Exception:
            time.sleep(1)
    return w, r

ok = fail = 0
t0 = time.time()
with ThreadPoolExecutor(max_workers=3) as ex:
    futs = {ex.submit(fetch_one, w): w for w in todo}
    for i, f in enumerate(as_completed(futs), 1):
        w, r = f.result()
        if r and r.get("senses"):
            for attempt in range(5):
                try:
                    conn.execute(
                        "INSERT OR REPLACE INTO word_defs(word,data,cached_at) "
                        "VALUES (?,?,datetime('now','localtime'))",
                        (w, json.dumps(r, ensure_ascii=False)))
                    conn.commit()
                    ok += 1
                    break
                except sqlite3.OperationalError:
                    time.sleep(0.5)
        else:
            fail += 1
        if i % 30 == 0:
            el = time.time() - t0
            print("进度 %d/%d 成功 %d 失败 %d 速率 %.1f 词/秒" %
                  (i, len(todo), ok, fail, i / el), flush=True)
conn.close()
print("完成：成功 %d，失败/未收录 %d，耗时 %.1f 分钟" %
      (ok, fail, (time.time() - t0) / 60), flush=True)
