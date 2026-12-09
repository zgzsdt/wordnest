# -*- coding: utf-8 -*-
"""种子数据入库：幂等，可反复执行。

run:  .venv\\Scripts\\python.exe seed_db.py
启动 Flask 时也会自动调用一次（先建表、再补数据）。
"""
import json
import os
import random
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

import db as dbm
import seed_data as sd

BASE = os.path.dirname(os.path.abspath(__file__))


def seed_affixes(conn):
    for kind, affix, meaning in sd.SEED_AFFIXES:
        conn.execute(
            "INSERT OR IGNORE INTO affixes(kind, affix, meaning) VALUES (?,?,?)",
            (kind, affix, meaning))


def seed_users(conn):
    for username, pwd, nickname in sd.DEMO_USERS:
        row = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
        if row:
            conn.execute("UPDATE users SET nickname=? WHERE id=?", (nickname, row["id"]))
        else:
            conn.execute(
                "INSERT INTO users(username, password_hash, nickname) VALUES (?,?,?)",
                (username, generate_password_hash(pwd), nickname))
    # 老库里没有 nickname 的账号，用用户名兜底
    conn.execute("UPDATE users SET nickname=username WHERE nickname IS NULL OR nickname=''")


def seed_curated(conn, force=False):
    """精讲词：义项 / 近义词 / 搭配，三层都挂到具体外键上。

    force=True 时强制用 seed_data 里的内容覆盖（初始化时用一次），
    平时启动用默认值，不覆盖页面上改过的数据。
    """
    for word, info in sd.CURATED.items():
        row = conn.execute("SELECT * FROM words WHERE word=? COLLATE NOCASE", (word,)).fetchone()
        if row:
            wid = row["id"]
            conn.execute(
                "UPDATE words SET phonetic=?, pos=?, meaning=?, level=?, source='curated', "
                "example=?, example_zh=? WHERE id=?",
                (info["phonetic"], info["pos"], info["meaning"], info["level"],
                 info["senses"][0][2], info["senses"][0][3], wid))
        else:
            cur = conn.execute(
                "INSERT INTO words(word, phonetic, pos, meaning, example, example_zh, "
                "freq, source, level) VALUES (?,?,?,?,?,?,?, 'curated', ?)",
                (word, info["phonetic"], info["pos"], info["meaning"],
                 info["senses"][0][2], info["senses"][0][3], 0, info["level"]))
            wid = cur.lastrowid

        # 义项：只在"还没有拆过义项"时铺一遍，避免覆盖用户后来改的内容
        has_multi = conn.execute(
            "SELECT COUNT(*) FROM word_senses WHERE word_id=? AND sense_no>1",
            (wid,)).fetchone()[0]
        if force or not has_multi:
            conn.execute("DELETE FROM word_collocations WHERE word_id=?", (wid,))
            conn.execute("DELETE FROM word_synonyms WHERE word_id=?", (wid,))
            conn.execute("DELETE FROM word_senses WHERE word_id=?", (wid,))
            for i, (pos, meaning, ex, ex_zh) in enumerate(info["senses"], 1):
                conn.execute(
                    "INSERT INTO word_senses(word_id, sense_no, pos, meaning, example, example_zh) "
                    "VALUES (?,?,?,?,?,?)", (wid, i, pos, meaning, ex, ex_zh))

        sense_ids = {r["sense_no"]: r["id"] for r in conn.execute(
            "SELECT id, sense_no FROM word_senses WHERE word_id=?", (wid,))}

        if force or conn.execute("SELECT COUNT(*) FROM word_synonyms WHERE word_id=?",
                                 (wid,)).fetchone()[0] == 0:
            for sense_no, syn, syn_mean in info["synonyms"]:
                conn.execute(
                    "INSERT INTO word_synonyms(word_id, sense_id, meaning, syn_word, syn_meaning) "
                    "VALUES (?,?,?,?,?)",
                    (wid, sense_ids.get(sense_no),
                     info["senses"][sense_no - 1][1], syn, syn_mean))

        if force or conn.execute("SELECT COUNT(*) FROM word_collocations WHERE word_id=?",
                                 (wid,)).fetchone()[0] == 0:
            for phrase, meaning, ex, ex_zh, sense_no in info["collocations"]:
                conn.execute(
                    "INSERT INTO word_collocations(word_id, sense_id, phrase, meaning, "
                    "example, example_zh) VALUES (?,?,?,?,?,?)",
                    (wid, sense_ids.get(sense_no), phrase, meaning, ex, ex_zh))


def seed_similar(conn):
    """形近词：老库里已有则只补 group_id/word_id 关联，不再重复导入。"""
    if conn.execute("SELECT COUNT(*) FROM similar_words").fetchone()[0] == 0:
        path = os.path.join(BASE, "similar_data.json")
        if not os.path.exists(path):
            return
        data = json.load(open(path, encoding="utf-8"))
        for gi, grp in enumerate(data["groups"], 1):
            cur = conn.execute(
                "INSERT INTO similar_groups(reason) VALUES (?)",
                ("考研形近组 %d（%d 词）" % (gi, len(grp)),))
            gid = cur.lastrowid
            for oi, w in enumerate(grp, 1):
                wid = conn.execute("SELECT id FROM words WHERE word=? COLLATE NOCASE",
                                   (w["w"],)).fetchone()
                conn.execute(
                    "INSERT INTO similar_words(group_id, word_id, word, phonetic, pos, meaning, ord) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (gid, wid["id"] if wid else None, w["w"], w.get("phon", ""),
                     w.get("pos", ""), w.get("mean", ""), oi))
        for e in data.get("extra", []):
            wid = conn.execute("SELECT id FROM words WHERE word=? COLLATE NOCASE",
                               (e["w"],)).fetchone()
            conn.execute(
                "INSERT INTO similar_words(group_id, word_id, word, meaning, ord) "
                "VALUES (NULL,?,?,?,0)",
                (wid["id"] if wid else None, e["w"], e.get("mean", "")))
    # 补 reason 与 word_id（老库或半途中断的情况）
    conn.execute("UPDATE similar_groups SET reason='形近词组 #' || id "
                 "WHERE reason IS NULL OR reason=''")


def seed_articles(conn):
    if conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]:
        return
    for art in sd.ARTICLES:
        cur = conn.execute(
            "INSERT INTO articles(title, subtitle, body, level) VALUES (?,?,?,?)",
            (art["title"], art["subtitle"], art["body"], art["level"]))
        aid = cur.lastrowid
        seen = set()
        tokens = art["body"].split("[[")
        for t in tokens[1:]:
            token = t.split("]]")[0].strip()
            if not token or token.lower() in seen:
                continue
            seen.add(token.lower())
            row = conn.execute("SELECT id FROM words WHERE word=? COLLATE NOCASE",
                               (token,)).fetchone()
            if row:
                conn.execute(
                    "INSERT OR IGNORE INTO article_words(article_id, word_id, token) "
                    "VALUES (?,?,?)", (aid, row["id"], token))


def seed_user_words(conn):
    """主账号单词本预置 24 词；其它演示账号也各放一批，让排行榜有区分度。"""
    main = conn.execute("SELECT id FROM users WHERE username='26101720725'").fetchone()
    if main and conn.execute("SELECT COUNT(*) FROM user_words WHERE user_id=?",
                             (main["id"],)).fetchone()[0] == 0:
        for w in sd.BOOK_SEED:
            row = conn.execute("SELECT id FROM words WHERE word=? COLLATE NOCASE", (w,)).fetchone()
            if row:
                conn.execute(
                    "INSERT OR IGNORE INTO user_words(user_id, word_id, status, starred) "
                    "VALUES (?,?, 'learning', 0)", (main["id"], row["id"]))

    others = conn.execute(
        "SELECT id, username FROM users WHERE username<>'26101720725' AND username<>'wangyiran'"
    ).fetchall()
    for i, u in enumerate(others):
        if conn.execute("SELECT COUNT(*) FROM user_words WHERE user_id=?",
                        (u["id"],)).fetchone()[0]:
            continue
        picks = sd.BOOK_SEED[i % 8:] + sd.BOOK_SEED[:i % 8]
        for w in picks[:10 + i * 2]:
            row = conn.execute("SELECT id FROM words WHERE word=? COLLATE NOCASE", (w,)).fetchone()
            if row:
                conn.execute(
                    "INSERT OR IGNORE INTO user_words(user_id, word_id, status) "
                    "VALUES (?,?, 'learning')", (u["id"], row["id"]))


def seed_logs(conn, force=False):
    """学习流水 + 训练记录：驱动打卡日历、周榜和正确率。

    只在库里没有流水时造一次；force=True 时清空演示账号的流水重建
    （仅用于初始化演示数据，正常启动不会调用 force）。
    """
    if conn.execute("SELECT COUNT(*) FROM study_logs").fetchone()[0] and not force:
        return
    rnd = random.Random(20261207)
    users = conn.execute("SELECT id, username FROM users ORDER BY id").fetchall()
    pool = [r["id"] for r in conn.execute(
        "SELECT id FROM words WHERE level='考研' ORDER BY freq DESC LIMIT 400")]
    if not pool:
        pool = [r["id"] for r in conn.execute("SELECT id FROM words ORDER BY id LIMIT 200")]
    if force:
        conn.execute("DELETE FROM study_logs")
        conn.execute("DELETE FROM quiz_records")

    today = date.today()
    # 每个账号的"连续打卡天数 / 今日学习量 / 训练题量"，让排行榜和热力图有区分度
    plan = {
        "26101720725": (13, 12, 46),   # 主账号：王一然
        "wangyiran": (10, 10, 30),
        "liwenjing": (11, 10, 28),
        "wangrui": (9, 9, 24),
        "zhaoyinuo": (8, 8, 16),
        "tianyuan": (6, 7, 18),
        "sunhaiming": (4, 6, 12),
    }
    fallback = [(13, 10, 20), (9, 8, 16), (7, 7, 14), (5, 6, 10), (11, 9, 18), (3, 5, 8)]

    # 主账号单词本：每 3 个词留 1 个"学习中"，其余"已掌握"。
    # 学习中的词只记 unknown / fuzzy（且写在最前面，不挤占"最近学习"的位置），
    # 这样启动时的状态校准逻辑不会把它们升级成 mastered。
    main = conn.execute("SELECT id FROM users WHERE username='26101720725'").fetchone()
    learning_ids = set()
    if main:
        rows = conn.execute("SELECT word_id FROM user_words WHERE user_id=? ORDER BY id",
                            (main["id"],)).fetchall()
        for i, r in enumerate(rows):
            wid = r["word_id"]
            if i % 3 == 0:
                learning_ids.add(wid)
                conn.execute(
                    "INSERT INTO study_logs(user_id, word_id, result, day) VALUES (?,?,?,?)",
                    (main["id"], wid, "unknown" if i % 6 == 0 else "fuzzy", today.isoformat()))
                conn.execute(
                    "UPDATE user_words SET status='learning' WHERE user_id=? AND word_id=?",
                    (main["id"], wid))
            else:
                conn.execute(
                    "UPDATE user_words SET status='mastered' WHERE user_id=? AND word_id=?",
                    (main["id"], wid))

    for idx, u in enumerate(users):
        streak, today_num, quiz_num = plan.get(u["username"], fallback[idx % len(fallback)])
        lo, hi = (12, 20) if u["username"] == "26101720725" else (8, 18)
        my_pool = pool
        if main and u["id"] == main["id"]:
            my_pool = [w for w in pool if w not in learning_ids] or pool
        for back in range(27, -1, -1):
            day = today - timedelta(days=back)
            if back < streak:
                n = today_num if back == 0 else rnd.randint(lo, hi)
            else:
                # 更早的日子按活跃度稀疏抽样，形成"最近在坚持"的形态
                if rnd.random() > 0.45 - 0.03 * idx:
                    continue
                n = rnd.randint(6, 15)
            for _ in range(n):
                wid = rnd.choice(my_pool)
                r = rnd.random()
                result = "known" if r < 0.66 else ("fuzzy" if r < 0.88 else "unknown")
                conn.execute(
                    "INSERT INTO study_logs(user_id, word_id, result, day) VALUES (?,?,?,?)",
                    (u["id"], wid, result, day.isoformat()))
        # 训练场记录：正确率 78%~92%
        ok_rate = 0.78 + 0.02 * (idx % 6)
        for _ in range(quiz_num):
            back = rnd.randint(0, 20)
            correct = 1 if rnd.random() < ok_rate else 0
            conn.execute(
                "INSERT INTO quiz_records(user_id, word_id, correct, day) VALUES (?,?,?,?)",
                (u["id"], rnd.choice(pool), correct,
                 (today - timedelta(days=back)).isoformat()))


def run():
    dbm.init_db()
    conn = dbm.connect()
    try:
        seed_affixes(conn)
        seed_users(conn)
        seed_curated(conn)
        seed_similar(conn)
        seed_articles(conn)
        seed_user_words(conn)
        seed_logs(conn)
        conn.commit()
        print("seed ok")
    finally:
        conn.close()


if __name__ == "__main__":
    run()