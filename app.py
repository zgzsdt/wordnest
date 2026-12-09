# -*- coding: utf-8 -*-
"""英语单词学习系统 · 后端（Flask + SQLite）

分层
----
db.py        连接 / 建表 / 索引 / 老库迁移
seed_data.py 词根词缀、精讲词、阅读文章、演示账号
seed_db.py   幂等入库
build_affix_links.py  预计算"词—词根"关联
app.py       页面路由 + REST API

接口一览（全部 JSON，未登录返回 401）
------------------------------------
GET    /api/overview              词库统计 + 个人学习统计
GET    /api/words?q&letter&page&size&sort   分页词表（轻量字段）
GET    /api/word/<id>             单词详情（义项 / 近义 / 搭配 / 词根 / 形近）
POST   /api/word                  新增单词
PUT    /api/word/<id>             修改单词（含子表整体替换）
DELETE /api/word/<id>             删除单词（级联）
GET    /api/search?q              全库搜索（服务端，最多 40 条）
GET    /api/sense/<id>            某个义项的同义表达
POST   /api/synonym               给义项加近义词
DELETE /api/synonym/<id>          删除近义词
GET    /api/affixes               词根词缀列表（带词数）
GET    /api/affix/<id>            某词根下的单词（分页）
GET    /api/similar?word=         形近词
GET    /api/graph?limit=          词群图（节点 + 边）
GET    /api/book                  我的单词本
POST   /api/book                  加入 / 移出 / 标记掌握
GET    /api/study?size&offset     学习队列
POST   /api/study/log             记一次学习
GET    /api/quiz?n=               训练场题目
POST   /api/quiz/log              记一次答题
GET    /api/together              打卡热力图 + 好友榜
GET    /api/article/<id>          阅读文章（含可点词）
GET    /api/def/<word>            朗文英英释义（缓存优先）
"""
import json
import os
import random
from datetime import date, timedelta

from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, g, jsonify)
from werkzeug.security import generate_password_hash, check_password_hash

import db as dbm
import ldoce
import seed_db

app = Flask(__name__)
app.secret_key = "english-words-demo-2026"
app.config["JSON_AS_ASCII"] = False
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)   # 记住登录 7 天
app.teardown_appcontext(dbm.close_db)


# ---------------------------------------------------------------------
# 通用工具
# ---------------------------------------------------------------------
def today_str():
    return date.today().isoformat()


def rows(cur):
    return [dict(r) for r in cur.fetchall()]


def one(sql, args=()):
    return dbm.get_db().execute(sql, args).fetchone()


def all_rows(sql, args=()):
    return rows(dbm.get_db().execute(sql, args))


def current_user_id():
    return session.get("user_id")


def saved_set(user_id, word_ids=None):
    """当前用户单词本里的 word_id 集合（只查本页涉及的 id，避免全表）"""
    if not user_id:
        return set()
    db = dbm.get_db()
    if word_ids:
        marks = ",".join("?" * len(word_ids))
        cur = db.execute(
            "SELECT word_id FROM user_words WHERE user_id=? AND word_id IN (%s)" % marks,
            (user_id, *word_ids))
    else:
        cur = db.execute("SELECT word_id FROM user_words WHERE user_id=?", (user_id,))
    return {r["word_id"] for r in cur.fetchall()}


def word_light(r, saved=frozenset()):
    return {
        "id": r["id"], "word": r["word"], "phonetic": r["phonetic"] or "",
        "pos": r["pos"] or "", "meaning": r["meaning"] or "",
        "freq": r["freq"] or 0, "level": r["level"] or "",
        "saved": r["id"] in saved,
    }


def user_stats(uid):
    """一次算清个人学习数据：今日、总量、正确率、连续天数、单词本。"""
    db = dbm.get_db()
    total = db.execute("SELECT COUNT(*) FROM study_logs WHERE user_id=?", (uid,)).fetchone()[0]
    known = db.execute("SELECT COUNT(*) FROM study_logs WHERE user_id=? AND result='known'",
                       (uid,)).fetchone()[0]
    today = db.execute("SELECT COUNT(*) FROM study_logs WHERE user_id=? AND day=?",
                       (uid, today_str())).fetchone()[0]
    saved = db.execute("SELECT COUNT(*) FROM user_words WHERE user_id=?", (uid,)).fetchone()[0]
    mastered = db.execute(
        "SELECT COUNT(*) FROM user_words WHERE user_id=? AND status='mastered'",
        (uid,)).fetchone()[0]
    q_total, q_ok = db.execute(
        "SELECT COUNT(*), COALESCE(SUM(correct),0) FROM quiz_records WHERE user_id=?",
        (uid,)).fetchone()
    days = [r["day"] for r in db.execute(
        "SELECT DISTINCT day FROM study_logs WHERE user_id=? ORDER BY day DESC LIMIT 400",
        (uid,)).fetchall()]
    streak, cursor = 0, date.today()
    day_set = set(days)
    while cursor.isoformat() in day_set:
        streak += 1
        cursor -= timedelta(days=1)
    return {
        "today": today, "total": total, "known": known, "streak": streak,
        "saved": saved, "mastered": mastered,
        "accuracy": round(known / total * 100, 1) if total else 0,
        "quiz_total": q_total or 0, "quiz_ok": q_ok or 0,
        "quiz_accuracy": round((q_ok or 0) / q_total * 100, 1) if q_total else 0,
        "active_days": len(days),
    }


def edit_distance(a, b):
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


# ---------------------------------------------------------------------
# 登录鉴权
# ---------------------------------------------------------------------
def login_required(view):
    def wrapped(*args, **kwargs):
        if not current_user_id():
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "msg": "请先登录"}), 401
            flash("请先登录", "warn")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    wrapped.__name__ = view.__name__
    return wrapped


# ---------------------------------------------------------------------
# 页面
# ---------------------------------------------------------------------
def _asset_version():
    """静态资源版本号 = style.css + app.js 的最新修改时间，改完样式不用手动清缓存。"""
    stamp = 0
    for name in ("style.css", "app.js"):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", name)
        try:
            st = os.stat(path)
            stamp = max(stamp, int(st.st_mtime) * 1000 + st.st_size % 1000)
        except OSError:
            pass
    return stamp or 1


# 拼写相似索引：{词: [邻居, ...]}，由 tools/build_spelling_index.py 预计算。
# 规则是「一个词里包着另一个」（abroad 里的 road / broad）、「只差一个字母」、
# 「字母顺序换一下」（board / broad、form / from）、「辅音骨架一样」（brd 家族）。
# 数据库里的形近词组来自资料和人工维护，不该被算法改写，所以这张表只往图上补节点。
_SPELLING_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "data", "spelling_neighbors.json")
_spelling_cache = {"mtime": 0.0, "data": {}}


def _spelling_neighbors(word):
    try:
        mt = os.stat(_SPELLING_PATH).st_mtime
    except OSError:
        return []
    if mt != _spelling_cache["mtime"]:
        try:
            with open(_SPELLING_PATH, "r", encoding="utf-8") as f:
                _spelling_cache["data"] = json.load(f)
            _spelling_cache["mtime"] = mt
        except (OSError, ValueError):
            return []
    return _spelling_cache["data"].get((word or "").lower(), [])


@app.route("/")
@login_required
def index():
    # 显示名每次都从库里现取：改了昵称不用重新登录，旧会话也不会继续显示旧名字
    uid = session.get("user_id")
    row = one("SELECT username, nickname FROM users WHERE id=?", (uid,)) if uid else None
    name = (row["nickname"] or row["username"]) if row else (session.get("nickname") or session.get("username"))
    return render_template("index.html",
                           username=name,
                           asset_v=_asset_version())


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        row = one("SELECT * FROM users WHERE username=?", (username,))
        if row and check_password_hash(row["password_hash"], password):
            session.clear()
            session.permanent = True
            session["user_id"] = row["id"]
            session["username"] = row["username"]
            session["nickname"] = row["nickname"] or row["username"]
            return redirect(url_for("index"))
        flash("用户名或密码错误", "err")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        nickname = request.form.get("nickname", "").strip() or username
        if not (2 <= len(username) <= 20):
            flash("用户名长度需在 2~20 个字符", "err")
        elif len(password) < 6:
            flash("密码至少 6 位", "err")
        elif password != confirm:
            flash("两次输入的密码不一致", "err")
        elif one("SELECT 1 FROM users WHERE username=?", (username,)):
            flash("该用户名已被注册", "err")
        else:
            db = dbm.get_db()
            db.execute("INSERT INTO users(username, password_hash, nickname) VALUES (?,?,?)",
                       (username, generate_password_hash(password), nickname))
            db.commit()
            flash("注册成功，请登录", "ok")
            return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("已退出登录", "ok")
    return redirect(url_for("login"))


@app.route("/demo")
def demo_login():
    """一键体验：直接用主演示账号登录（求职演示用，账号只用于本地展示）。"""
    row = one("SELECT * FROM users WHERE username=?", ("26101720725",))
    if not row:
        flash("演示账号不存在，请先运行 seed_db.py", "err")
        return redirect(url_for("login"))
    session.clear()
    session.permanent = True
    session["user_id"] = row["id"]
    session["username"] = row["username"]
    session["nickname"] = row["nickname"] or row["username"]
    return redirect(url_for("index"))


# ---------------------------------------------------------------------
# 统计 / 词表
# ---------------------------------------------------------------------
@app.route("/api/overview")
@login_required
def api_overview():
    db = dbm.get_db()
    uid = current_user_id()

    def count(sql, args=()):
        return db.execute(sql, args).fetchone()[0]

    stats = {
        "words": count("SELECT COUNT(*) FROM words"),
        "senses": count("SELECT COUNT(*) FROM word_senses"),
        "synonyms": count("SELECT COUNT(*) FROM word_synonyms"),
        "collocations": count("SELECT COUNT(*) FROM word_collocations"),
        "affixes": count("SELECT COUNT(*) FROM affixes"),
        "relations": {
            "affix_links": count("SELECT COUNT(*) FROM word_affixes"),
            "similar_links": count("SELECT COUNT(*) FROM similar_words"),
            "sense_synonyms": count("SELECT COUNT(*) FROM word_synonyms WHERE sense_id IS NOT NULL"),
            "articles": count("SELECT COUNT(*) FROM article_words"),
            "saved": count("SELECT COUNT(*) FROM user_words"),
            "logs": count("SELECT COUNT(*) FROM study_logs"),
        },
        "user": user_stats(uid),
        "recent": all_rows(
            "SELECT l.word_id, w.word, w.meaning, l.result, MAX(l.id) AS last_id "
            "FROM study_logs l JOIN words w ON w.id=l.word_id WHERE l.user_id=? "
            "GROUP BY l.word_id ORDER BY last_id DESC LIMIT 8",
            (uid,)),
        "hot": all_rows(
            "SELECT id, word, phonetic, pos, meaning, freq FROM words "
            "WHERE level='考研' ORDER BY freq DESC LIMIT 6"),
        "letters": {r["l"]: r["c"] for r in db.execute(
            "SELECT lower(substr(word,1,1)) AS l, COUNT(*) AS c FROM words GROUP BY l")},
    }
    return jsonify({"ok": True, **stats})


@app.route("/api/letters")
@login_required
def api_letters():
    """A-Z 索引：每个首字母下面有多少词，供词群图 / 单词本的索引条使用。"""
    db = dbm.get_db()
    rows = db.execute(
        "SELECT lower(substr(word, 1, 1)) AS c, COUNT(*) AS n FROM words GROUP BY c").fetchall()
    letters, other = {}, 0
    for r in rows:
        c = r["c"] or ""
        if len(c) == 1 and "a" <= c <= "z":
            letters[c] = r["n"]
        else:
            other += r["n"]
    for c in "abcdefghijklmnopqrstuvwxyz":
        letters.setdefault(c, 0)
    return jsonify({"ok": True, "letters": letters, "other": other,
                    "total": sum(letters.values()) + other})


@app.route("/api/words")
@login_required
def api_words():
    db = dbm.get_db()
    q = (request.args.get("q") or "").strip()
    letter = (request.args.get("letter") or "").strip().lower()
    sort = request.args.get("sort") or "freq"
    try:
        page = max(1, int(request.args.get("page", 1)))
        size = min(600, max(6, int(request.args.get("size", 24))))
    except ValueError:
        page, size = 1, 24

    where, args = [], []
    if q:
        where.append("(word LIKE ? OR meaning LIKE ?)")
        args += ["%" + q + "%", "%" + q + "%"]
    if letter and letter != "all":
        where.append("word LIKE ?")
        args.append(letter + "%")
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    order = "word COLLATE NOCASE" if sort == "alpha" else "freq DESC, word COLLATE NOCASE"

    total = db.execute("SELECT COUNT(*) FROM words " + clause, args).fetchone()[0]
    items = all_rows(
        "SELECT id, word, phonetic, pos, meaning, freq, level FROM words %s "
        "ORDER BY %s LIMIT ? OFFSET ?" % (clause, order),
        (*args, size, (page - 1) * size))
    saved = saved_set(current_user_id(), [r["id"] for r in items])
    pages = max(1, (total + size - 1) // size)
    return jsonify({"ok": True, "total": total, "page": page, "size": size,
                    "pages": pages, "sort": sort,
                    "items": [word_light(r, saved) for r in items]})


@app.route("/api/search")
@login_required
def api_search():
    q = (request.args.get("q") or "").strip()
    if not q:
        return jsonify({"ok": True, "q": q, "total": 0, "items": []})
    db = dbm.get_db()
    like = "%" + q + "%"
    total = db.execute(
        "SELECT COUNT(*) FROM words WHERE word LIKE ? OR meaning LIKE ?", (like, like)).fetchone()[0]
    items = all_rows(
        "SELECT id, word, phonetic, pos, meaning, freq, level FROM words "
        "WHERE word LIKE ? OR meaning LIKE ? "
        "ORDER BY (word = ? COLLATE NOCASE) DESC, freq DESC LIMIT 40",
        (like, like, q))
    saved = saved_set(current_user_id(), [r["id"] for r in items])
    return jsonify({"ok": True, "q": q, "total": total,
                    "items": [word_light(r, saved) for r in items]})


@app.route("/api/word/<int:wid>")
@login_required
def api_word(wid):
    db = dbm.get_db()
    row = db.execute("SELECT * FROM words WHERE id=?", (wid,)).fetchone()
    if not row:
        return jsonify({"ok": False, "msg": "单词不存在"}), 404
    uid = current_user_id()
    senses = all_rows(
        "SELECT id, sense_no, pos, meaning, example, example_zh FROM word_senses "
        "WHERE word_id=? ORDER BY sense_no, id", (wid,))
    syns = all_rows(
        "SELECT s.id, s.sense_id, s.meaning, s.syn_word, s.syn_meaning, "
        "COALESCE(s.kind,'synonym') AS kind "
        "FROM word_synonyms s "
        "WHERE s.word_id=? "
        # 词库里还没有这个词条时不画：点了只会落到“词库里没有这个词”那一页
        "AND EXISTS (SELECT 1 FROM words w2 WHERE w2.word = s.syn_word COLLATE NOCASE) "
        "ORDER BY s.sense_id IS NULL, s.sense_id, s.id", (wid,))
    for s in senses:
        s["synonyms"] = [x for x in syns if x["sense_id"] == s["id"]]
    orphan = [x for x in syns if x["sense_id"] is None]
    collos = all_rows(
        "SELECT id, sense_id, phrase, meaning, example, example_zh FROM word_collocations "
        "WHERE word_id=? ORDER BY id", (wid,))
    affixes = all_rows(
        "SELECT a.id, a.kind, a.affix, a.meaning, wa.pos_in FROM word_affixes wa "
        "JOIN affixes a ON a.id=wa.affix_id WHERE wa.word_id=? "
        "ORDER BY CASE a.kind WHEN 'prefix' THEN 0 WHEN 'root' THEN 1 ELSE 2 END, "
        "length(a.affix) DESC", (wid,))
    similar = all_rows(
        "SELECT sw.word, sw.meaning, sw.group_id, sw.word_id, sg.reason, "
        "COALESCE(NULLIF(sw.phonetic,''), w2.phonetic, '') AS phonetic, "
        "COALESCE(NULLIF(sw.pos,''), w2.pos, '') AS pos "
        "FROM similar_words sw "
        "LEFT JOIN similar_groups sg ON sg.id=sw.group_id "
        "LEFT JOIN words w2 ON w2.id=sw.word_id "
        "WHERE sw.group_id IN (SELECT group_id FROM similar_words WHERE word=? COLLATE NOCASE "
        "AND group_id IS NOT NULL) AND lower(sw.word)<>lower(?) "
        "ORDER BY sw.group_id, sw.ord LIMIT 12", (row["word"], row["word"]))
    seen_sim, sim_dedup = set(), []
    for x in similar:                      # 同一个词可能在两个组里，按词去重
        key = (x["word"] or "").lower()
        if key in seen_sim:
            continue
        seen_sim.add(key)
        sim_dedup.append(x)
    similar = sim_dedup
    # 再按拼写补几个：资料里的形近组只收了「教学上常一起讲的」那些，abroad 那组原本
    # 只有 aboard，而 road / broad / board / bored 明明是同一串字母变出来的，看图时也该在一起。
    # 上限 8 个 —— 形近束排在 324 环上，再多就挤成一团了
    if len(similar) < 8:
        extra = [w for w in _spelling_neighbors(row["word"]) if w.lower() not in seen_sim]
        extra = extra[:8 - len(similar)]
        if extra:
            marks = ",".join("?" * len(extra))
            found = {r["word"].lower(): r for r in all_rows(
                "SELECT id, word, phonetic, pos, meaning FROM words "
                "WHERE word COLLATE NOCASE IN (%s)" % marks, extra)}
            for w in extra:
                r2 = found.get(w.lower())
                if not r2:
                    continue
                similar.append({"word": r2["word"], "meaning": r2["meaning"] or "",
                                "group_id": 0, "word_id": r2["id"],
                                "reason": "拼写相似", "phonetic": r2["phonetic"] or "",
                                "pos": r2["pos"] or ""})
                seen_sim.add(w.lower())
    defs = one("SELECT data FROM word_defs WHERE word=?", (row["word"].lower(),))
    # 反向近义：别的词把当前词列成近义词（approach → method 时，method 图上也要有 approach）
    inbound = all_rows(
        "SELECT DISTINCT w.id, w.word, w.phonetic, w.meaning, s.syn_meaning "
        "FROM word_synonyms s JOIN words w ON w.id=s.word_id "
        "WHERE lower(s.syn_word)=lower(?) AND w.id<>? "
        # 已经在本词自己的近义/替换/同类里出现过的，不重复算成“反向近义”
        "AND NOT EXISTS (SELECT 1 FROM word_synonyms x "
        "                WHERE x.word_id=? AND lower(x.syn_word)=lower(w.word)) "
        "ORDER BY w.freq DESC, w.word LIMIT 10", (row["word"], wid, wid))
    sim_gids = [r["group_id"] for r in db.execute(
        "SELECT DISTINCT group_id FROM similar_words WHERE word_id=? AND group_id IS NOT NULL "
        "ORDER BY group_id", (wid,)).fetchall()]
    uw = one("SELECT status, starred FROM user_words WHERE user_id=? AND word_id=?", (uid, wid))
    # 同主题：跨词的第 5 类关系。主题是按 pos 归并出的考研话题大类（金融 / 政治 / 人物…），
    # 同一主题下的词不是同义词，但读同一篇文章时常常一起出现，所以单独成一类。
    # theme 允许多值（"人物与传记,政治与外交"），统一用 LIKE 模糊匹配
    theme_name = row["theme"] or ""
    theme_block = None
    if theme_name:
        names = [x for x in theme_name.split(",") if x]
        likes = ["%,{},%".format(n) for n in names]
        like_sql = " OR ".join(["','||theme||',' LIKE ?"] * len(likes))
        theme_total = db.execute(
            "SELECT COUNT(*) FROM words WHERE " + like_sql, likes).fetchone()[0]
        # 先给"同一个语义小类"的词（yield 先看到 harvest/plow/crop 这类农业词），
        # 不够再用同一话题里的高频词补到 14 个
        same_pos = all_rows(
            "SELECT id, word, phonetic, meaning FROM words "
            "WHERE (" + like_sql + ") AND COALESCE(pos,'')=? AND id<>? "
            "ORDER BY freq DESC, word LIMIT 14", likes + [row["pos"] or "", wid]) \
            if (row["pos"] or "") else []
        seen = {x["word"].lower() for x in same_pos}
        if len(same_pos) < 14:
            for x in all_rows(
                    "SELECT id, word, phonetic, meaning FROM words WHERE (" + like_sql +
                    ") AND id<>? ORDER BY freq DESC, word LIMIT 60", likes + [wid]):
                if len(same_pos) >= 14:
                    break
                if x["word"].lower() in seen:
                    continue
                seen.add(x["word"].lower())
                same_pos.append(x)
        theme_block = {"name": theme_name, "total": theme_total,
                       "names": names, "words": same_pos}
    data = {
        "id": row["id"], "word": row["word"], "phonetic": row["phonetic"] or "",
        "pos": row["pos"] or "", "meaning": row["meaning"] or "",
        "example": row["example"] or "", "example_zh": row["example_zh"] or "",
        "freq": row["freq"] or 0, "level": row["level"] or "", "source": row["source"] or "",
        "senses": senses, "orphan_synonyms": orphan, "collocations": collos,
        "affixes": affixes, "similar": similar, "similar_group_ids": sim_gids,
        "inbound": inbound, "theme": theme_block,
        "defs": json.loads(defs["data"]).get("senses", []) if defs else [],
        "saved": bool(uw), "status": uw["status"] if uw else "",
        "starred": bool(uw["starred"]) if uw else False,
    }
    return jsonify({"ok": True, "word": data})


@app.route("/api/themes")
@login_required
def api_themes():
    """所有考研话题大类 + 词数，给话题网络总览页用。一词属两话题会两边各计一次。"""
    db = dbm.get_db()
    rows = db.execute(
        "SELECT theme, COUNT(*) AS c FROM words "
        "WHERE COALESCE(theme,'')<>'' GROUP BY theme").fetchall()
    cnt = {}
    for r in rows:
        for p in r["theme"].split(","):
            if p:
                cnt[p] = cnt.get(p, 0) + r["c"]
    themes = [{"name": k, "total": v} for k, v in sorted(cnt.items(), key=lambda x: -x[1])]
    covered = db.execute(
        "SELECT COUNT(*) FROM words WHERE COALESCE(theme,'')<>''").fetchone()[0]
    total = db.execute("SELECT COUNT(*) FROM words").fetchone()[0]
    return jsonify({"ok": True, "themes": themes, "covered": covered, "total": total})


@app.route("/api/theme/<path:name>")
@login_required
def api_theme(name):
    """某个话题下的全部词，按真题频次排。"""
    db = dbm.get_db()
    items = all_rows(
        "SELECT id, word, phonetic, meaning, pos, freq FROM words "
        "WHERE ','||theme||',' LIKE ? ORDER BY freq DESC, word", ("%," + name + ",%",))
    if not items:
        return jsonify({"ok": False, "msg": "没有这个主题"}), 404
    return jsonify({"ok": True, "theme": name, "total": len(items), "words": items})


def _replace_children(db, wid, data):
    """整体替换子表；近义词按 sense_no 挂到具体义项（sense_id 外键）。"""
    # 关系类型（严格同义 / 阅读替换 / 同类词）不在编辑表单里，重建前先记下来，
    # 否则用户点一次“保存”就会把标注全冲成 synonym
    old_kind = {}
    for r in db.execute(
            "SELECT syn_word, COALESCE(kind,'synonym') AS kind FROM word_synonyms WHERE word_id=?",
            (wid,)):
        old_kind.setdefault((r["syn_word"] or "").strip().lower(), r["kind"])
    db.execute("DELETE FROM word_collocations WHERE word_id=?", (wid,))
    db.execute("DELETE FROM word_synonyms WHERE word_id=?", (wid,))
    db.execute("DELETE FROM word_senses WHERE word_id=?", (wid,))
    sense_id_by_no = {}
    for i, it in enumerate(data.get("senses", []), 1):
        meaning = (it.get("meaning") or "").strip()
        if not meaning:
            continue
        cur = db.execute(
            "INSERT INTO word_senses(word_id, sense_no, pos, meaning, example, example_zh) "
            "VALUES (?,?,?,?,?,?)",
            (wid, i, (it.get("pos") or "").strip(), meaning,
             (it.get("example") or "").strip(), (it.get("example_zh") or "").strip()))
        sense_id_by_no[i] = cur.lastrowid
        sense_id_by_no[it.get("sense_no") or i] = cur.lastrowid
    for it in data.get("synonyms", []):
        if not (it.get("syn_word") or "").strip():
            continue
        no = it.get("sense_no")
        try:
            no = int(no) if no not in (None, "") else None
        except (TypeError, ValueError):
            no = None
        db.execute(
            "INSERT INTO word_synonyms(word_id, sense_id, meaning, syn_word, syn_meaning, kind) "
            "VALUES (?,?,?,?,?,?)",
            (wid, sense_id_by_no.get(no), (it.get("meaning") or "").strip(),
             it["syn_word"].strip(), (it.get("syn_meaning") or "").strip(),
             (it.get("kind") or "").strip()
             or old_kind.get(it["syn_word"].strip().lower()) or "synonym"))
    for it in data.get("collocations", []):
        if not (it.get("phrase") or "").strip():
            continue
        no = it.get("sense_no")
        try:
            no = int(no) if no not in (None, "") else None
        except (TypeError, ValueError):
            no = None
        db.execute(
            "INSERT INTO word_collocations(word_id, sense_id, phrase, meaning, example, "
            "example_zh) VALUES (?,?,?,?,?,?)",
            (wid, sense_id_by_no.get(no), it["phrase"].strip(),
             (it.get("meaning") or "").strip(), (it.get("example") or "").strip(),
             (it.get("example_zh") or "").strip()))


def _replace_similar(db, wid, word, items):
    """形近词组：把「这个词的形近词」整体重写进它所在的主组。

    similar_words 是「组」结构，一组被多个词共享，所以这里动的是组而不是孤立行：
    1) 以该词所在的最小 group_id 为主组；组内除自己之外的成员按提交顺序重写；
    2) 该词若同时散落在其他组（历史数据里存在），保存时把它从那些组里摘出来，
       让它最终只属于一个组 —— 否则「删掉的词又冒出来」。
    """
    if items is None:
        return
    gids = [r["group_id"] for r in db.execute(
        "SELECT DISTINCT group_id FROM similar_words WHERE word_id=? AND group_id IS NOT NULL",
        (wid,)).fetchall()]
    if not gids:
        gids = [r["group_id"] for r in db.execute(
            "SELECT DISTINCT group_id FROM similar_words WHERE word=? COLLATE NOCASE "
            "AND group_id IS NOT NULL", (word,)).fetchall()]
    gid = min(gids) if gids else None

    clean, seen = [], {word.lower()}
    for it in items:
        w = (it.get("word") or "").strip()
        if not w or w.lower() in seen:
            continue
        seen.add(w.lower())
        clean.append(it)

    if gid is None:
        if not clean:
            return
        gid = db.execute("INSERT INTO similar_groups(reason) VALUES (?)",
                         ("形近词组 · 手动维护",)).lastrowid
        db.execute(
            "INSERT INTO similar_words(group_id, word_id, word, phonetic, pos, meaning, ord) "
            "VALUES (?,?,?,'','','',0)", (gid, wid, word))

    # 从其他组里摘掉自己，并清理被摘空的组
    for other in gids:
        if other == gid:
            continue
        db.execute("DELETE FROM similar_words WHERE group_id=? AND lower(word)=lower(?)",
                   (other, word))
        if not db.execute("SELECT 1 FROM similar_words WHERE group_id=?", (other,)).fetchone():
            db.execute("DELETE FROM similar_groups WHERE id=?", (other,))

    mine = db.execute(
        "SELECT id FROM similar_words WHERE group_id=? AND lower(word)=lower(?)",
        (gid, word)).fetchone()
    if not mine:
        db.execute("INSERT INTO similar_words(group_id, word_id, word, ord) VALUES (?,?,?,0)",
                   (gid, wid, word))

    db.execute("DELETE FROM similar_words WHERE group_id=? AND lower(word)<>lower(?)",
               (gid, word))
    for i, it in enumerate(clean, 1):
        w = it["word"].strip()
        other = db.execute("SELECT id FROM words WHERE word=? COLLATE NOCASE LIMIT 1",
                           (w,)).fetchone()
        db.execute(
            "INSERT INTO similar_words(group_id, word_id, word, phonetic, pos, meaning, ord) "
            "VALUES (?,?,?,?,?,?,?)",
            (gid, other["id"] if other else None, w,
             (it.get("phonetic") or "").strip(), (it.get("pos") or "").strip(),
             (it.get("meaning") or "").strip(), i))


@app.route("/api/word", methods=["POST"])
@login_required
def api_add_word():
    data = request.get_json(silent=True) or {}
    word = (data.get("word") or "").strip()
    meaning = (data.get("meaning") or "").strip()
    if not word or not meaning:
        return jsonify({"ok": False, "msg": "单词和释义不能为空"}), 400
    db = dbm.get_db()
    if db.execute("SELECT 1 FROM words WHERE word=? COLLATE NOCASE", (word,)).fetchone():
        return jsonify({"ok": False, "msg": "该单词已存在"}), 409
    cur = db.execute(
        "INSERT INTO words(word, phonetic, pos, meaning, example, example_zh, level, "
        "source, created_by) VALUES (?,?,?,?,?,?,?, 'manual', ?)",
        (word, (data.get("phonetic") or "").strip(), (data.get("pos") or "").strip(),
         meaning, (data.get("example") or "").strip(),
         (data.get("example_zh") or "").strip(), (data.get("level") or "考研").strip(),
         current_user_id()))
    wid = cur.lastrowid
    _replace_children(db, wid, data)
    _replace_similar(db, wid, word, data.get("similar"))
    db.commit()
    return jsonify({"ok": True, "id": wid})


@app.route("/api/word/<int:wid>", methods=["PUT"])
@login_required
def api_update_word(wid):
    db = dbm.get_db()
    row = db.execute("SELECT id FROM words WHERE id=?", (wid,)).fetchone()
    if not row:
        return jsonify({"ok": False, "msg": "单词不存在"}), 404
    data = request.get_json(silent=True) or {}
    word = (data.get("word") or "").strip()
    meaning = (data.get("meaning") or "").strip()
    if not word or not meaning:
        return jsonify({"ok": False, "msg": "单词和释义不能为空"}), 400
    dup = db.execute("SELECT id FROM words WHERE word=? COLLATE NOCASE AND id<>?",
                     (word, wid)).fetchone()
    if dup:
        return jsonify({"ok": False, "msg": "已有同名单词"}), 409
    db.execute(
        "UPDATE words SET word=?, phonetic=?, pos=?, meaning=?, example=?, example_zh=?, "
        "level=? WHERE id=?",
        (word, (data.get("phonetic") or "").strip(), (data.get("pos") or "").strip(),
         meaning, (data.get("example") or "").strip(),
         (data.get("example_zh") or "").strip(),
         (data.get("level") or "考研").strip(), wid))
    _replace_children(db, wid, data)
    _replace_similar(db, wid, word, data.get("similar"))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/word/<int:wid>", methods=["DELETE"])
@login_required
def api_delete_word(wid):
    db = dbm.get_db()
    row = db.execute("SELECT word FROM words WHERE id=?", (wid,)).fetchone()
    if not row:
        return jsonify({"ok": False, "msg": "单词不存在"}), 404
    word = row["word"]
    wl = (word or "").strip().lower()
    # 义项、近义、搭配、词缀、形近成员、单词本、学习记录都靠外键级联，删主表即可
    db.execute("DELETE FROM words WHERE id=?", (wid,))
    # 但近义词的 syn_word 是"字符串"不是外键，级联管不到它：
    # 不清理的话，abandon 图上还会继续把 forsake 画成节点，点一下又会被自动重新入库
    cleaned = db.execute(
        "DELETE FROM word_synonyms WHERE lower(trim(syn_word))=?", (wl,)).rowcount
    # 朗文释义缓存按词名存，留着会让下次重新添加时取到旧数据，也一并清掉
    db.execute("DELETE FROM word_defs WHERE lower(trim(word))=?", (wl,))
    # 形近成员若因外键关闭而残留（word_id 被置空），按词名兜底
    try:
        db.execute("DELETE FROM similar_words WHERE lower(trim(word))=? AND word_id IS NULL", (wl,))
    except Exception:
        pass
    db.commit()
    return jsonify({"ok": True, "word": word, "cleaned": max(cleaned, 0)})


# ---------------------------------------------------------------------
# 一义多词 / 词根词缀 / 形近词
# ---------------------------------------------------------------------
@app.route("/api/sense/<int:sid>")
@login_required
def api_sense(sid):
    db = dbm.get_db()
    s = db.execute("SELECT s.*, w.word AS head_word FROM word_senses s "
                   "JOIN words w ON w.id=s.word_id WHERE s.id=?", (sid,)).fetchone()
    if not s:
        return jsonify({"ok": False, "msg": "义项不存在"}), 404
    syns = all_rows(
        "SELECT id, syn_word, syn_meaning, meaning FROM word_synonyms "
        "WHERE sense_id=? ORDER BY id", (sid,))
    core = (s["meaning"] or "").split("；")[0].split("，")[0].strip() or s["meaning"]
    others = all_rows(
        "SELECT DISTINCT w.id, w.word, w.phonetic, w.meaning, w.pos FROM word_senses s2 "
        "JOIN words w ON w.id=s2.word_id "
        "WHERE s2.id<>? AND s2.word_id<>? AND (s2.meaning LIKE ? OR ? LIKE '%'||s2.meaning||'%') "
        "ORDER BY w.freq DESC LIMIT 12",
        (sid, s["word_id"], "%" + core + "%", core))
    return jsonify({"ok": True, "sense": dict(s), "core": core,
                    "synonyms": syns, "others": others})


@app.route("/api/synonym", methods=["POST"])
@login_required
def api_add_synonym():
    data = request.get_json(silent=True) or {}
    sid = data.get("sense_id")
    syn = (data.get("syn_word") or "").strip()
    if not sid or not syn:
        return jsonify({"ok": False, "msg": "义项和近义词不能为空"}), 400
    db = dbm.get_db()
    s = db.execute("SELECT word_id, meaning FROM word_senses WHERE id=?", (sid,)).fetchone()
    if not s:
        return jsonify({"ok": False, "msg": "义项不存在"}), 404
    kind = (data.get("kind") or "").strip()
    if kind not in ("synonym", "replace", "category"):
        kind = "synonym"
    cur = db.execute(
        "INSERT INTO word_synonyms(word_id, sense_id, meaning, syn_word, syn_meaning, kind) "
        "VALUES (?,?,?,?,?,?)",
        (s["word_id"], sid, s["meaning"], syn,
         (data.get("syn_meaning") or "").strip(), kind))
    db.commit()
    return jsonify({"ok": True, "id": cur.lastrowid})


@app.route("/api/synonym/<int:sid>", methods=["DELETE"])
@login_required
def api_del_synonym(sid):
    db = dbm.get_db()
    db.execute("DELETE FROM word_synonyms WHERE id=?", (sid,))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/affixes")
@login_required
def api_affixes():
    data = all_rows(
        "SELECT a.id, a.kind, a.affix, a.meaning, COUNT(wa.id) AS words "
        "FROM affixes a LEFT JOIN word_affixes wa ON wa.affix_id=a.id "
        "GROUP BY a.id ORDER BY words DESC, a.id")
    return jsonify({"ok": True, "affixes": data})


@app.route("/api/affix/<int:aid>")
@login_required
def api_affix(aid):
    db = dbm.get_db()
    affix = db.execute("SELECT id, kind, affix, meaning FROM affixes WHERE id=?", (aid,)).fetchone()
    if not affix:
        return jsonify({"ok": False, "msg": "词缀不存在"}), 404
    try:
        page = max(1, int(request.args.get("page", 1)))
        size = min(60, max(6, int(request.args.get("size", 24))))
    except ValueError:
        page, size = 1, 24
    total = db.execute("SELECT COUNT(*) FROM word_affixes WHERE affix_id=?", (aid,)).fetchone()[0]
    items = all_rows(
        "SELECT w.id, w.word, w.phonetic, w.pos, w.meaning, w.freq, w.level "
        "FROM word_affixes wa JOIN words w ON w.id=wa.word_id "
        "WHERE wa.affix_id=? ORDER BY w.freq DESC, w.word LIMIT ? OFFSET ?",
        (aid, size, (page - 1) * size))
    saved = saved_set(current_user_id(), [r["id"] for r in items])
    return jsonify({"ok": True, "affix": dict(affix), "total": total, "page": page,
                    "pages": max(1, (total + size - 1) // size),
                    "items": [word_light(r, saved) for r in items]})


@app.route("/api/similar")
@login_required
def api_similar():
    word = (request.args.get("word") or "").strip()
    if not word:
        return jsonify({"ok": False, "msg": "缺少 word 参数"}), 400
    db = dbm.get_db()
    groups = []
    gids = [r["group_id"] for r in db.execute(
        "SELECT DISTINCT group_id FROM similar_words WHERE word=? COLLATE NOCASE "
        "AND group_id IS NOT NULL", (word,)).fetchall()]
    for gid in gids:
        meta = db.execute("SELECT reason FROM similar_groups WHERE id=?", (gid,)).fetchone()
        items = all_rows(
            "SELECT word, word_id, phonetic, pos, meaning FROM similar_words "
            "WHERE group_id=? ORDER BY ord", (gid,))
        groups.append({"group_id": gid, "reason": meta["reason"] if meta else "",
                       "words": items})
    # 没有现成组时，用编辑距离在"同首字母、长度相近"的候选里找
    computed = []
    if not groups:
        cands = all_rows(
            "SELECT id, word, phonetic, pos, meaning FROM words "
            "WHERE word LIKE ? AND length(word) BETWEEN ? AND ? LIMIT 400",
            (word[0] + "%", len(word) - 2, len(word) + 2))
        scored = []
        for c in cands:
            if c["word"].lower() == word.lower():
                continue
            d = edit_distance(word.lower(), c["word"].lower())
            if d <= 2:
                scored.append((d, c))
        scored.sort(key=lambda x: (x[0], len(x[1]["word"])))
        computed = [{"word": c["word"], "word_id": c["id"], "phonetic": c["phonetic"],
                     "pos": c["pos"], "meaning": c["meaning"]} for _, c in scored[:10]]
    return jsonify({"ok": True, "word": word, "groups": groups, "computed": computed})


@app.route("/api/similar_groups")
@login_required
def api_similar_groups():
    """形近词组总览：分页返回组 + 组内词，供"形近词"页直接铺卡片。"""
    db = dbm.get_db()
    try:
        page = max(1, int(request.args.get("page", 1)))
        size = min(40, max(6, int(request.args.get("size", 16))))
    except ValueError:
        page, size = 1, 16
    total = db.execute("SELECT COUNT(*) FROM similar_groups").fetchone()[0]
    groups = all_rows(
        "SELECT id, reason FROM similar_groups ORDER BY id LIMIT ? OFFSET ?",
        (size, (page - 1) * size))
    for gp in groups:
        gp["words"] = all_rows(
            "SELECT word, word_id, phonetic, pos, meaning FROM similar_words "
            "WHERE group_id=? ORDER BY ord", (gp["id"],))
    return jsonify({"ok": True, "total": total, "page": page,
                    "pages": max(1, (total + size - 1) // size), "groups": groups})


@app.route("/api/graph")
@login_required
def api_graph():
    """词群图：取若干"形近组"当骨架，组内两两为边；
    再补上同根边与近义边（两端的词都在节点集里才连）。"""
    db = dbm.get_db()
    gids = [r["group_id"] for r in db.execute(
        "SELECT group_id, COUNT(*) AS n FROM similar_words WHERE group_id IS NOT NULL "
        "AND word_id IS NOT NULL GROUP BY group_id HAVING n>=4 ORDER BY n DESC LIMIT 6")]
    if not gids:
        gids = [r["group_id"] for r in db.execute(
            "SELECT group_id, COUNT(*) AS n FROM similar_words WHERE group_id IS NOT NULL "
            "AND word_id IS NOT NULL GROUP BY group_id ORDER BY n DESC LIMIT 6")]
    if not gids:
        return jsonify({"ok": True, "nodes": [], "edges": [], "isolated": []})

    marks = ",".join("?" * len(gids))
    nodes, pos, seen_word = [], {}, set()
    for r in db.execute(
            "SELECT sw.word_id AS id, w.word, w.meaning, w.freq, sw.group_id AS gid "
            "FROM similar_words sw JOIN words w ON w.id=sw.word_id "
            "WHERE sw.group_id IN (%s) AND sw.word_id IS NOT NULL "
            "ORDER BY sw.group_id, sw.ord" % marks, gids):
        key = (r["word"] or "").lower()
        if r["id"] in pos or key in seen_word:      # 同一个词只留一个节点
            continue
        pos[r["id"]] = len(nodes)
        seen_word.add(key)
        nodes.append({"id": r["id"], "word": r["word"], "meaning": r["meaning"] or "",
                      "freq": r["freq"] or 0, "gid": r["gid"]})

    edges, seen = [], set()

    def add(a, b, kind):
        if not a or not b or a == b:
            return
        key = (min(a, b), max(a, b))
        if key in seen:
            return
        seen.add(key)
        edges.append({"a": a, "b": b, "type": kind})

    groups = {}
    for n in nodes:
        groups.setdefault(n.pop("gid"), []).append(n["id"])
    for ids in groups.values():                      # 形近组内两两相连
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                add(ids[i], ids[j], "similar")

    word2id = {n["word"].lower(): n["id"] for n in nodes}
    for r in db.execute("SELECT word_id, syn_word FROM word_synonyms"):   # 近义边
        other = word2id.get((r["syn_word"] or "").strip().lower())
        if other and r["word_id"] in pos:
            add(r["word_id"], other, "syn")

    ids = [n["id"] for n in nodes]
    ph = ",".join("?" * len(ids))
    for r in db.execute(                                                  # 同根边
            "SELECT wa1.word_id AS a, wa2.word_id AS b FROM word_affixes wa1 "
            "JOIN word_affixes wa2 ON wa1.affix_id=wa2.affix_id AND wa1.word_id<wa2.word_id "
            "JOIN affixes f ON f.id=wa1.affix_id "
            "WHERE f.kind='root' AND wa1.word_id IN (%s) AND wa2.word_id IN (%s)" % (ph, ph),
            ids + ids):
        add(r["a"], r["b"], "root")

    linked = {e["a"] for e in edges} | {e["b"] for e in edges}
    for n in nodes:
        n["degree"] = sum(1 for e in edges if n["id"] in (e["a"], e["b"]))
        n["size"] = 6 + min(5, n["degree"] // 2)
    edges = edges[:120]
    return jsonify({"ok": True, "nodes": nodes, "edges": edges,
                    "isolated": [n["word"] for n in nodes if n["id"] not in linked]})


# ---------------------------------------------------------------------
# 单词本 / 学习 / 训练场
# ---------------------------------------------------------------------
@app.route("/api/book")
@login_required
def api_book():
    uid = current_user_id()
    status = request.args.get("status") or "all"
    where, args = ["uw.user_id=?"], [uid]
    if status in ("new", "learning", "mastered"):
        where.append("uw.status=?")
        args.append(status)
    items = all_rows(
        "SELECT w.id, w.word, w.phonetic, w.pos, w.meaning, w.freq, w.level, "
        "uw.status, uw.starred, uw.added_at FROM user_words uw JOIN words w ON w.id=uw.word_id "
        "WHERE " + " AND ".join(where) + " ORDER BY uw.id DESC", args)
    counts = {r["status"]: r["c"] for r in all_rows(
        "SELECT status, COUNT(*) AS c FROM user_words WHERE user_id=? GROUP BY status", (uid,))}
    counts["all"] = sum(counts.values())
    return jsonify({"ok": True, "items": items, "counts": counts})


@app.route("/api/book", methods=["POST"])
@login_required
def api_book_op():
    data = request.get_json(silent=True) or {}
    wid = data.get("word_id")
    action = data.get("action") or "add"
    if not wid:
        return jsonify({"ok": False, "msg": "缺少 word_id"}), 400
    db = dbm.get_db()
    uid = current_user_id()
    if not db.execute("SELECT 1 FROM words WHERE id=?", (wid,)).fetchone():
        return jsonify({"ok": False, "msg": "单词不存在"}), 404
    if action == "remove":
        db.execute("DELETE FROM user_words WHERE user_id=? AND word_id=?", (uid, wid))
    elif action == "star":
        db.execute("UPDATE user_words SET starred=1-starred WHERE user_id=? AND word_id=?",
                   (uid, wid))
    elif action == "status":
        st = data.get("status") if data.get("status") in ("new", "learning", "mastered") else "learning"
        db.execute(
            "INSERT INTO user_words(user_id, word_id, status) VALUES (?,?,?) "
            "ON CONFLICT(user_id, word_id) DO UPDATE SET status=excluded.status",
            (uid, wid, st))
    else:
        db.execute("INSERT OR IGNORE INTO user_words(user_id, word_id, status) "
                   "VALUES (?,?, 'learning')", (uid, wid))
    db.commit()
    row = db.execute("SELECT status, starred FROM user_words WHERE user_id=? AND word_id=?",
                     (uid, wid)).fetchone()
    return jsonify({"ok": True, "saved": bool(row),
                    "status": row["status"] if row else "",
                    "starred": bool(row["starred"]) if row else False})


@app.route("/api/study")
@login_required
def api_study():
    uid = current_user_id()
    try:
        size = min(60, max(5, int(request.args.get("size", 30))))
        offset = max(0, int(request.args.get("offset", 0)))
    except ValueError:
        size, offset = 30, 0
    db = dbm.get_db()
    total = db.execute(
        "SELECT COUNT(*) FROM words w WHERE NOT EXISTS (SELECT 1 FROM user_words uw "
        "WHERE uw.user_id=? AND uw.word_id=w.id AND uw.status='mastered')", (uid,)).fetchone()[0]
    items = all_rows(
        "SELECT w.id, w.word, w.phonetic, w.pos, w.meaning, w.freq, w.level, "
        "(SELECT COUNT(*) FROM word_senses s WHERE s.word_id=w.id) AS sense_count "
        "FROM words w WHERE NOT EXISTS (SELECT 1 FROM user_words uw "
        "WHERE uw.user_id=? AND uw.word_id=w.id AND uw.status='mastered') "
        "ORDER BY (SELECT 1 FROM user_words uw2 WHERE uw2.user_id=? AND uw2.word_id=w.id "
        "AND uw2.status='learning') DESC, (w.source='curated') DESC, w.freq DESC, w.word "
        "LIMIT ? OFFSET ?", (uid, uid, size, offset))
    saved = saved_set(uid, [r["id"] for r in items])
    for it in items:
        it["saved"] = it["id"] in saved
    return jsonify({"ok": True, "total": total, "items": items, "offset": offset})


@app.route("/api/study/log", methods=["POST"])
@login_required
def api_study_log():
    data = request.get_json(silent=True) or {}
    wid = data.get("word_id")
    result = data.get("result") if data.get("result") in ("known", "fuzzy", "unknown") else "fuzzy"
    if not wid:
        return jsonify({"ok": False, "msg": "缺少 word_id"}), 400
    db = dbm.get_db()
    uid = current_user_id()
    db.execute("INSERT INTO study_logs(user_id, word_id, result, day) VALUES (?,?,?,?)",
               (uid, wid, result, today_str()))
    status = "mastered" if result == "known" else "learning"
    db.execute(
        "INSERT INTO user_words(user_id, word_id, status) VALUES (?,?,?) "
        "ON CONFLICT(user_id, word_id) DO UPDATE SET status=CASE "
        "WHEN excluded.status='mastered' THEN 'mastered' ELSE user_words.status END",
        (uid, wid, status))
    db.commit()
    return jsonify({"ok": True, "stats": user_stats(uid)})


@app.route("/api/quiz")
@login_required
def api_quiz():
    try:
        n = min(20, max(4, int(request.args.get("n", 10))))
    except ValueError:
        n = 10
    db = dbm.get_db()
    picks = all_rows(
        "SELECT id, word, phonetic, pos, meaning FROM words WHERE freq>0 "
        "ORDER BY RANDOM() LIMIT ?", (n,))
    distractor_pool = all_rows(
        "SELECT pos, meaning FROM words WHERE meaning<>'' ORDER BY RANDOM() LIMIT 240")
    items = []
    for p in picks:
        opts = [p["meaning"]]
        same_pos = [d["meaning"] for d in distractor_pool
                    if d["pos"] == p["pos"] and d["meaning"] not in opts]
        other = [d["meaning"] for d in distractor_pool if d["meaning"] not in opts]
        for pool in (same_pos, other):
            for m in pool:
                if len(opts) >= 4:
                    break
                if m not in opts:
                    opts.append(m)
        if len(opts) < 4:
            continue
        opts = opts[:4]
        correct = opts[0]
        random.shuffle(opts)
        items.append({"word_id": p["id"], "word": p["word"], "phonetic": p["phonetic"],
                      "pos": p["pos"], "options": opts,
                      "answer": opts.index(correct)})
    return jsonify({"ok": True, "items": items})


@app.route("/api/quiz/log", methods=["POST"])
@login_required
def api_quiz_log():
    data = request.get_json(silent=True) or {}
    wid = data.get("word_id")
    if not wid:
        return jsonify({"ok": False, "msg": "缺少 word_id"}), 400
    db = dbm.get_db()
    uid = current_user_id()
    db.execute("INSERT INTO quiz_records(user_id, word_id, correct, day) VALUES (?,?,?,?)",
               (uid, wid, 1 if data.get("correct") else 0, today_str()))
    db.commit()
    return jsonify({"ok": True, "stats": user_stats(uid)})


@app.route("/api/together")
@login_required
def api_together():
    db = dbm.get_db()
    uid = current_user_id()
    today = date.today()
    start = today - timedelta(days=27)
    raw = {r["day"]: r["c"] for r in db.execute(
        "SELECT day, COUNT(*) c FROM study_logs WHERE user_id=? AND day>=? GROUP BY day",
        (uid, start.isoformat()))}
    heatmap = []
    for i in range(28):
        d = (start + timedelta(days=i)).isoformat()
        heatmap.append({"day": d, "count": raw.get(d, 0)})
    week_start = (today - timedelta(days=6)).isoformat()
    board = all_rows(
        "SELECT u.id, COALESCE(NULLIF(u.nickname,''), u.username) AS nickname, "
        "(SELECT COUNT(*) FROM study_logs l WHERE l.user_id=u.id AND l.day=?) AS today, "
        "(SELECT COUNT(*) FROM study_logs l WHERE l.user_id=u.id AND l.day>=?) AS week, "
        "(SELECT COUNT(*) FROM study_logs l WHERE l.user_id=u.id) AS total, "
        "(SELECT COUNT(*) FROM user_words w WHERE w.user_id=u.id) AS saved "
        "FROM users u ORDER BY week DESC, total DESC", (today.isoformat(), week_start))
    return jsonify({"ok": True, "heatmap": heatmap, "board": board, "me": uid})


@app.route("/api/article/<int:aid>")
@login_required
def api_article(aid):
    db = dbm.get_db()
    art = db.execute("SELECT * FROM articles WHERE id=?", (aid,)).fetchone()
    if not art:
        return jsonify({"ok": False, "msg": "文章不存在"}), 404
    marks = all_rows(
        "SELECT aw.word_id, aw.token, w.word, w.phonetic, w.pos, w.meaning "
        "FROM article_words aw JOIN words w ON w.id=aw.word_id WHERE aw.article_id=?",
        (aid,))
    return jsonify({"ok": True, "article": dict(art), "marks": marks,
                    "count": len(marks)})


@app.route("/api/def/<path:word>")
@login_required
def api_def(word):
    word = (word or "").strip().lower()
    if not word:
        return jsonify({"ok": False, "msg": "单词为空"}), 400
    db = dbm.get_db()
    # 本地词库里的音标做兜底，保证老缓存（没有音标字段）也能显示
    wrow = db.execute("SELECT id, phonetic FROM words WHERE word=? COLLATE NOCASE", (word,)).fetchone()
    local_phon = (wrow["phonetic"] or "") if wrow else ""
    row = db.execute("SELECT data, word_id FROM word_defs WHERE word=?", (word,)).fetchone()
    if row:
        data = json.loads(row["data"])
        return jsonify({"ok": True, "word": word, "senses": data.get("senses", []),
                        "phon": data.get("phon") or local_phon,
                        "url": ldoce.page_url(word), "from_cache": True})
    try:
        result = ldoce.lookup(word, timeout=8)
    except Exception:
        result = None
    if not result or not result.get("senses"):
        return jsonify({"ok": True, "word": word, "senses": [],
                        "url": ldoce.page_url(word),
                        "from_cache": False, "msg": "词典暂无该词条"})
    wid = wrow
    db.execute(
        "INSERT OR REPLACE INTO word_defs(word, word_id, data, cached_at) "
        "VALUES (?,?,?,datetime('now','localtime'))",
        (word, wid["id"] if wid else None,
         json.dumps(result, ensure_ascii=False)))
    db.commit()
    return jsonify({"ok": True, "word": word, "senses": result["senses"],
                    "phon": result.get("phon") or local_phon,
                    "url": result.get("url") or ldoce.page_url(word),
                    "from_cache": False})


# ---------------------------------------------------------------------
# 启动
# ---------------------------------------------------------------------
def bootstrap():
    dbm.init_db()
    seed_db.run()


if __name__ == "__main__":
    bootstrap()
    app.run(host="127.0.0.1", port=5000, debug=False)