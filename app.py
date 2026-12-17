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
GET    /api/sense-suggest?meaning=  按释义找全库同义说法（义项近义自动匹配）
POST   /api/synonym               给义项加近义词
DELETE /api/synonym/<id>          删除近义词
GET    /api/affixes               词根词缀列表（带词数）
GET    /api/affix/<id>            某词根下的单词（分页）
GET    /api/similar?word=         形近词（含「拼写里包着它」的拆法）
GET    /api/contain?short&type&q= 词形拆解：一个词包着另一个词，摊开成 leg + end
GET    /api/graph?limit=          词群图（节点 + 边）
GET    /api/book                  我的单词本
POST   /api/book                  加入 / 移出 / 标记掌握
GET    /api/study?size&offset     学习队列
POST   /api/study/log             记一次学习
GET    /api/quiz?n=               训练场题目
POST   /api/quiz/log              记一次答题
GET    /api/def/<word>            朗文英英释义（缓存优先）
GET    /api/audio/<word>?accent=  单词发音（英/美），取一次落盘到 data/audio/
"""
import csv
import io
import json
import os
import random
import re
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta

from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, g, jsonify, send_file, make_response, abort)
from werkzeug.security import generate_password_hash, check_password_hash

import db as dbm
import ldoce
import seed_db
import zh_syn

app = Flask(__name__)
# 密钥只从环境变量读；本地没配就退回固定串（并在控制台提醒一句），避免把真密钥写进公开仓库
app.secret_key = os.environ.get("WORDNEST_SECRET") or "english-words-demo-2026"
if not os.environ.get("WORDNEST_SECRET"):
    print("[warn] 未设置 WORDNEST_SECRET，正在使用演示密钥；部署前请配置环境变量。")
app.config["JSON_AS_ASCII"] = False
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)   # 记住登录 7 天
# Cookie 既不让 JS 读、也不随便跨站带：Lax 挡掉跨站 POST 携带会话
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("WORDNEST_HTTPS") == "1"   # 上 HTTPS 后设 1
app.teardown_appcontext(dbm.close_db)


# ---------------------------------------------------------------------
# 安全：统一响应头 + 改数据必须证明「请求来自本站页面」
# ---------------------------------------------------------------------
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


@app.after_request
def _security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    # 接口里是登录用户的学习记录，不让浏览器 / 中间代理缓存
    if request.path.startswith("/api/"):
        resp.headers.setdefault("Cache-Control", "no-store")
    return resp


@app.before_request
def _csrf_guard():
    """改数据（POST/PUT/DELETE）必须带 X-Requested-With，或 Origin/Referer 同源。

    浏览器跨站请求带不了自定义头，也伪造不了 Origin；curl 这类非浏览器客户端
    本来就没有 cookie，放行不带 Origin 的请求不会引入 CSRF。
    """
    if request.method in SAFE_METHODS or not request.path.startswith("/api/"):
        return None
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return None
    origin = request.headers.get("Origin")
    referer = request.headers.get("Referer")
    host = request.host
    if origin:
        if urllib.parse.urlsplit(origin).netloc == host:
            return None
    elif referer:
        if urllib.parse.urlsplit(referer).netloc == host:
            return None
    else:
        return None                      # 非浏览器客户端（无 Origin 无 Referer）
    return jsonify({"ok": False, "msg": "请求缺少来源标记，已拦截", "code": 403}), 403


# ---------------------------------------------------------------------
# 统一错误出口：/api/* 一律回 JSON，别让前端拿到一页 HTML
# ---------------------------------------------------------------------
def _err(exc, code, msg):
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "msg": msg, "code": code}), code
    try:
        return render_template("error.html", code=code, msg=msg), code
    except Exception:       # 模板本身坏了也不能把错误页变成 500
        return ("<!doctype html><meta charset='utf-8'><title>%d</title>"
                "<h1>%d</h1><p>%s</p><p><a href='/'>回首页</a></p>" % (code, code, msg)), code


@app.errorhandler(404)
def _h404(exc):
    return _err(exc, 404, "页面或接口不存在")


@app.errorhandler(405)
def _h405(exc):
    return _err(exc, 405, "请求方法不允许")


@app.errorhandler(500)
def _h500(exc):
    return _err(exc, 500, "服务器内部错误")


@app.errorhandler(OverflowError)
def _hoverflow(exc):
    """URL / JSON 里的整数大到 SQLite 装不下时给 400，而不是炸成 500"""
    return _err(exc, 400, "参数超出范围")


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


# 字面包含的拆法：{"end": {"legend": {parts:["leg","end"], ...}}}，由
# tools/build_contain_split.py 预计算。legend / agenda / gender 这些「字面包含但
# 语义无关」的词不删除——它们正是要看构词结构的地方，所以这里只补拆法，不动邻居表。
_CONTAIN_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "data", "contain_splits.json")
_contain_cache = {"mtime": 0.0, "data": {}}


def _load_contains():
    try:
        mt = os.stat(_CONTAIN_PATH).st_mtime
    except OSError:
        return {}
    if mt != _contain_cache["mtime"]:
        idx = {}
        try:
            with open(_CONTAIN_PATH, "r", encoding="utf-8") as f:
                for short, rows in json.load(f).items():
                    idx[short] = {}
                    for r in rows:              # 短词是 JSON 的键，补回行里好拼拆解式
                        r["short"] = short
                        idx[short][r["w"].lower()] = r
        except (OSError, ValueError):
            idx = {}
        _contain_cache["data"] = idx
        _contain_cache["mtime"] = mt
    return _contain_cache["data"]


def _contain_split(base, other):
    """base 与 other 之间若有一个包着另一个，返回长词的字面拆法，否则 None。

    两个方向都试：end→legend 是 end 被包，offend→off 是 off 被包。
    """
    idx = _load_contains()
    if not idx:
        return None
    a, b = (base or "").lower(), (other or "").lower()
    row = idx.get(a, {}).get(b)
    if not row:
        row = idx.get(b, {}).get(a)
    if not row:
        return None
    parts = [p for p in (row["pre"], row["short"] if "short" in row else "", row["post"]) if p]
    if not parts:
        return None
    return {"word": row["w"], "parts": parts, "type": row["type"],
            "pos": row["pos"], "formula": " + ".join(parts)}


@app.route("/")
@login_required
def index():
    # 显示名每次都从库里现取：改了昵称不用重新登录，旧会话也不会继续显示旧名字
    uid = session.get("user_id")
    row = one("SELECT username, nickname FROM users WHERE id=?", (uid,)) if uid else None
    name = (row["nickname"] or row["username"]) if row else (session.get("nickname") or session.get("username"))
    resp = make_response(render_template("index.html",
                                         username=name,
                                         asset_v=_asset_version()))
    # 页面本体的缓存也禁掉：只给 app.js 换版本号还不够，
    # 浏览器若把旧首页整个缓存下来，就会继续按旧的 asset_v 去取旧的 app.js，
    # 于是「改完了刷新还是老样子」。
    resp.headers["Cache-Control"] = "no-store, must-revalidate"
    resp.headers["Pragma"] = "no-cache"
    return resp


@app.after_request
def _no_store_api(resp):
    """接口一律不许浏览器缓存。

    Flask 的 JSON 响应没有 Last-Modified，浏览器会自己做启发式缓存，结果就是
    后端顺序/数据都改了、页面上还是旧的（刷新也不一定好，得 Ctrl+F5）。
    统一打 no-store，省得每次改完都要教用户强刷。
    """
    if request.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store, must-revalidate"
        resp.headers["Pragma"] = "no-cache"
    return resp


# ---------------------------------------------------------------------
# 登录失败限速：同一 IP 5 分钟内最多失败 N 次（默认 8），防在线撞库
# ---------------------------------------------------------------------
LOGIN_MAX_FAILS = int(os.environ.get("WORDNEST_LOGIN_MAX_FAILS", "8"))
LOGIN_WINDOW = int(os.environ.get("WORDNEST_LOGIN_WINDOW", "300"))
_login_fails = {}          # ip -> [失败次数, 第一次失败的 ts]


def login_throttled(ip):
    rec = _login_fails.get(ip)
    if not rec:
        return False
    n, first = rec
    if time.time() - first > LOGIN_WINDOW:
        _login_fails.pop(ip, None)
        return False
    return n >= LOGIN_MAX_FAILS


def login_mark_fail(ip):
    now = time.time()
    rec = _login_fails.get(ip)
    if not rec or now - rec[1] > LOGIN_WINDOW:
        _login_fails[ip] = [1, now]
    else:
        rec[0] += 1


def reset_login_throttle():
    """测试/运维手动解锁用"""
    _login_fails.clear()


# ---------------------------------------------------------------------
# 注册限速：同一 IP 1 小时内最多注册 N 个号（默认 5），防脚本灌用户表
# ---------------------------------------------------------------------
REGISTER_MAX = int(os.environ.get("WORDNEST_REGISTER_MAX", "5"))
REGISTER_WINDOW = int(os.environ.get("WORDNEST_REGISTER_WINDOW", "3600"))
_register_hits = {}        # ip -> [次数, 第一次的 ts]


def register_throttled(ip):
    rec = _register_hits.get(ip)
    if not rec:
        return False
    n, first = rec
    if time.time() - first > REGISTER_WINDOW:
        _register_hits.pop(ip, None)
        return False
    return n >= REGISTER_MAX


def register_mark(ip):
    now = time.time()
    rec = _register_hits.get(ip)
    if not rec or now - rec[1] > REGISTER_WINDOW:
        _register_hits[ip] = [1, now]
    else:
        rec[0] += 1


def reset_register_throttle():
    """测试/运维手动解锁用"""
    _register_hits.clear()


@app.route("/login", methods=["GET", "POST"])#登录
def login():
    if request.method == "POST":
        ip = request.remote_addr or "?"
        if login_throttled(ip):
            flash("尝试次数过多，请 5 分钟后再试", "err")
            return render_template("login.html"), 429
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        row = one("SELECT * FROM users WHERE username=?", (username,))
        if row and check_password_hash(row["password_hash"], password):
            _login_fails.pop(ip, None)
            session.clear()
            session.permanent = True
            session["user_id"] = row["id"]
            session["username"] = row["username"]
            session["nickname"] = row["nickname"] or row["username"]
            return redirect(url_for("index"))
        login_mark_fail(ip)
        flash("用户名或密码错误", "err")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])#注册
def register():
    if request.method == "POST":
        ip = request.remote_addr or "?"
        if register_throttled(ip):
            flash("注册太频繁，请 1 小时后再试", "err")
            return render_template("register.html"), 429
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        nickname = request.form.get("nickname", "").strip()[:20] or username
        if not (2 <= len(username) <= 20):
            flash("用户名长度需在 2~20 个字符", "err")
        elif not re.fullmatch(r"[A-Za-z0-9_\u4e00-\u9fa5.\-]{2,20}", username):
            flash("用户名只能用中英文、数字、下划线、点、横线", "err")
        elif not (6 <= len(password) <= 128):
            flash("密码长度需在 6~128 位", "err")
        elif password != confirm:
            flash("两次输入的密码不一致", "err")
        elif one("SELECT 1 FROM users WHERE username=?", (username,)):
            flash("该用户名已被注册", "err")
        else:
            db = dbm.get_db()
            db.execute("INSERT INTO users(username, password_hash, nickname) VALUES (?,?,?)",
                       (username, generate_password_hash(password), nickname))
            db.commit()
            register_mark(ip)
            flash("注册成功，请登录", "ok")
            return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/logout")#退出登录
def logout():
    session.clear()
    flash("已退出登录", "ok")
    return redirect(url_for("login"))


@app.route("/demo")#演示账号
def demo_login():
    """一键体验：直接用主演示账号登录（求职演示用，账号只用于本地展示）。
    公网部署时设 WORDNEST_DEMO=0 关掉，免得任何人都能一键进这个账号。"""
    if os.environ.get("WORDNEST_DEMO", "1") not in ("1", "true", "yes"):
        abort(404)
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
@app.route("/api/health")
def api_health():
    """健康检查：给容器 / 反向代理 / CI 用，只读一次词数，不暴露用户数据"""
    try:
        db = dbm.get_db()
        n = db.execute("SELECT COUNT(*) FROM words").fetchone()[0]
        return jsonify({"ok": True, "db": "ok", "words": n})
    except Exception as exc:          # 库坏了要能一眼看出来，而不是 200
        return jsonify({"ok": False, "db": "error", "msg": str(exc)}), 503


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
    sort = request.args.get("sort") or "alpha"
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
    pages = max(1, (total + size - 1) // size)
    page = min(page, pages)                 # 页码越界就落到最后一页，别回一屏空列表
    items = all_rows(
        "SELECT id, word, phonetic, pos, meaning, freq, level FROM words %s "
        "ORDER BY %s LIMIT ? OFFSET ?" % (clause, order),
        (*args, size, (page - 1) * size))
    saved = saved_set(current_user_id(), [r["id"] for r in items])
    return jsonify({"ok": True, "total": total, "page": page, "size": size,
                    "pages": pages, "sort": sort,
                    "items": [word_light(r, saved) for r in items]})


def _lev1(a, b):
    """编辑距离是否 ≤1（a 是用户输入，b 是词条）。只判是/否，扫描 6 千多词足够快。"""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la > lb:
        a, b, la, lb = b, a, lb, la
    i = 0
    while i < la and a[i] == b[i]:
        i += 1
    if la == lb:
        return a[i + 1:] == b[i + 1:]
    return a[i:] == b[i + 1:]


@app.route("/api/search")
@login_required
def api_search():
    """全库搜索：词条名 → 主释义 → 义项释义 → 近义/替换释义，都没命中再按拼写纠错兜底。

    排序优先级（数字越小越前）：0 词条完全命中、1 词条前缀、2 词条包含、
    3 主释义、4 义项释义、5 替换/近义释义、9 拼写纠错。
    返回里带 hit / hit_text，前端能说清"为什么搜到它"。
    """
    q = (request.args.get("q") or "").strip()
    limit = min(60, max(1, request.args.get("limit", type=int) or 40))
    if not q:
        return jsonify({"ok": True, "q": q, "total": 0, "items": [], "fuzzy": False})

    like = "%" + q + "%"
    hit_map = {}

    def take(rows, rank, hit, text_fn):
        for r in rows:
            old = hit_map.get(r["id"])
            if old is None or rank < old["rank"]:
                hit_map[r["id"]] = {"rank": rank, "hit": hit, "hit_text": text_fn(r), "row": r}

    base = "SELECT id, word, phonetic, pos, meaning, freq, level FROM words "
    # ① 词条本身：完全命中 > 前缀 > 包含
    take(all_rows(base + "WHERE word = ? COLLATE NOCASE LIMIT 5", (q,)),
         0, "word", lambda r: r["word"])
    take(all_rows(base + "WHERE word LIKE ? COLLATE NOCASE AND word <> ? COLLATE NOCASE "
                        "ORDER BY length(word), word COLLATE NOCASE LIMIT 25", (q + "%", q)),
         1, "word", lambda r: r["word"])
    take(all_rows(base + "WHERE word LIKE ? AND word NOT LIKE ? "
                        "ORDER BY length(word), word COLLATE NOCASE LIMIT 25", (like, q + "%")),
         2, "word", lambda r: r["word"])
    # ② 词条主释义
    take(all_rows(base + "WHERE meaning LIKE ? ORDER BY freq DESC, word COLLATE NOCASE LIMIT 30", (like,)),
         3, "meaning", lambda r: r["meaning"])
    # ③ 义项释义：attain 的「②购买」只写在这一层，主释义里查不到
    take(all_rows("SELECT w.id, w.word, w.phonetic, w.pos, w.meaning, w.freq, w.level, "
                  "(s.meaning || '') AS hit_text "
                  "FROM words w JOIN word_senses s ON s.word_id = w.id "
                  "WHERE s.meaning LIKE ? ORDER BY w.freq DESC, w.word COLLATE NOCASE LIMIT 30", (like,)),
         4, "sense", lambda r: r["hit_text"])
    # ④ 近义 / 阅读替换的中文释义：搜「获得」也能找到 attain
    take(all_rows("SELECT w.id, w.word, w.phonetic, w.pos, w.meaning, w.freq, w.level, "
                  "(s.syn_word || ' ' || COALESCE(s.syn_meaning, '')) AS hit_text "
                  "FROM words w JOIN word_synonyms s ON s.word_id = w.id "
                  "WHERE s.syn_meaning LIKE ? ORDER BY w.freq DESC, w.word COLLATE NOCASE LIMIT 30", (like,)),
         5, "synonym", lambda r: r["hit_text"])

    # ⑤ 一个都没命中，且输入是英文单词：按编辑距离 1 找"是不是拼错了"
    fuzzy = False
    if not hit_map and re.fullmatch(r"[A-Za-z]{4,}", q):
        low = q.lower()
        n = 0
        for r in all_rows(base):
            if _lev1(low, r["word"].lower()):
                hit_map[r["id"]] = {"rank": 9, "hit": "fuzzy", "hit_text": r["word"], "row": r}
                n += 1
                if n >= 10:
                    break
        fuzzy = n > 0

    ordered = sorted(hit_map.values(),
                     key=lambda x: (x["rank"], len(x["row"]["word"]), x["row"]["word"].lower()))[:limit]
    saved = saved_set(current_user_id(), [x["row"]["id"] for x in ordered])
    items = []
    for x in ordered:
        light = word_light(x["row"], saved)
        light["hit"] = x["hit"]
        light["hit_text"] = (x["hit_text"] or "").strip()
        items.append(light)
    return jsonify({"ok": True, "q": q, "total": len(hit_map), "items": items, "fuzzy": fuzzy})


@app.route("/api/word/<int:wid>")
@login_required
def api_word(wid):
    db = dbm.get_db()
    if wid <= 0 or wid > 2 ** 63 - 1:      # 位数过长时 SQLite 会抛 OverflowError，先挡掉
        return jsonify({"ok": False, "msg": "单词不存在"}), 404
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
        "ORDER BY s.sense_id IS NULL, s.sense_id, s.syn_word COLLATE NOCASE", (wid,))
    for s in senses:
        s["synonyms"] = [x for x in syns if x["sense_id"] == s["id"]]
    orphan = [x for x in syns if x["sense_id"] is None]
    collos = all_rows(
        "SELECT id, sense_id, phrase, meaning, example, example_zh FROM word_collocations "
        "WHERE word_id=? ORDER BY phrase COLLATE NOCASE, id", (wid,))
    affixes = all_rows(
        "SELECT a.id, a.kind, a.affix, a.meaning, wa.pos_in FROM word_affixes wa "
        "JOIN affixes a ON a.id=wa.affix_id WHERE wa.word_id=? "
        "ORDER BY CASE a.kind WHEN 'prefix' THEN 0 WHEN 'root' THEN 1 ELSE 2 END, "
        "length(a.affix) DESC", (wid,))
    similar = all_rows(
        "SELECT sw.word, "
        # 快照里的释义可能被编辑弹窗的空输入框冲掉，词库里有这个词就用词库那份兜底
        "COALESCE(NULLIF(sw.meaning,''), w2.meaning, '') AS meaning, sw.group_id, sw.word_id, sg.reason, "
        "COALESCE(NULLIF(sw.phonetic,''), w2.phonetic, '') AS phonetic, "
        "COALESCE(NULLIF(sw.pos,''), w2.pos, '') AS pos "
        "FROM similar_words sw "
        "LEFT JOIN similar_groups sg ON sg.id=sw.group_id "
        "LEFT JOIN words w2 ON w2.id=sw.word_id "
        "WHERE sw.group_id IN (SELECT group_id FROM similar_words WHERE word=? COLLATE NOCASE "
        "AND group_id IS NOT NULL) AND lower(sw.word)<>lower(?) "
        "ORDER BY sw.group_id, sw.ord", (row["word"], row["word"]))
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
    # 补的时候不再截到 8 个：spelling_neighbors.json 里每条边两头都写了对方，
    # 这边一截就会把「wit 有 fit、fit 没有 wit」那种单边又造回来。
    # 人工组 + 拼写这两份都各自双向，合起来才保证任何两个词要么互相都在、要么都不在。
    extra = [w for w in _spelling_neighbors(row["word"]) if w.lower() not in seen_sim]
    if extra:
        # 用户手动删过的不再自动补回来（否则「删了又冒出来」）
        hidden = {r["word"] for r in db.execute(
            "SELECT word FROM similar_hidden WHERE word_id=?", (wid,)).fetchall()}
        if hidden:
            extra = [w for w in extra if w.lower() not in hidden]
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
    # 字面包含的形近词（legend / agenda / gender 这种）不删，改成把拆法摆出来：
    # 「legend = leg + end」能拆开，「agenda = ag + end + a」拆不开，一眼看得出区别
    for x in similar:
        sp = _contain_split(row["word"], x["word"])
        if sp:
            x["split"] = sp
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
        # 一个词可能挂两个话题（farmer = 人物与传记 + 农业与畜牧）。这两个话题必须分开取词：
        # 混在一起按 pos/频次排，farmer 会推荐一排 president / director，「农业与畜牧」
        # 下面一个农业词都没有。所以逐话题取，单话题 14 个、双话题各 8 个，
        # 每个话题内部仍然是「同一语义小类优先，再用高频补」。
        per = 14 if len(names) == 1 else 8
        groups = []
        for n in names:
            like_n = "%,{},%".format(n)
            total_n = db.execute(
                "SELECT COUNT(*) FROM words WHERE ','||theme||',' LIKE ?", (like_n,)).fetchone()[0]
            rows_n = all_rows(
                "SELECT id, word, phonetic, meaning FROM words "
                "WHERE ','||theme||',' LIKE ? AND id<>? "
                "ORDER BY CASE WHEN COALESCE(pos,'')=? THEN 0 ELSE 1 END, "
                "freq DESC, word COLLATE NOCASE LIMIT ?",
                (like_n, wid, row["pos"] or "", per))
            groups.append({"name": n, "total": total_n, "words": rows_n})
        merged, seen_w = [], set()
        for g in groups:
            for x in g["words"]:
                k = x["word"].lower()
                if k in seen_w:
                    continue
                seen_w.add(k)
                merged.append(x)
        theme_block = {"name": theme_name, "total": theme_total, "names": names,
                       "words": merged[:14], "groups": groups}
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
    """所有话题大类 + 词数，给话题网络总览页用。一词属两话题会两边各计一次。
    themes 登记表里的空话题也返回（用户自建还没挂词时照样能看到卡片）。"""
    db = dbm.get_db()
    rows = db.execute(
        "SELECT theme, COUNT(*) AS c FROM words "
        "WHERE COALESCE(theme,'')<>'' GROUP BY theme").fetchall()
    cnt = {}
    for r in rows:
        for p in r["theme"].split(","):
            if p:
                cnt[p] = cnt.get(p, 0) + r["c"]
    # 登记表里的话题（含空话题），补 desc / builtin
    reg = {}
    for r in db.execute("SELECT name, desc, builtin, sort FROM themes"):
        reg[r["name"]] = {"desc": r["desc"] or "", "builtin": r["builtin"], "sort": r["sort"]}
    # words.theme 里出现过、但登记表漏了的历史遗留名字，也兜底列上
    for k in cnt:
        reg.setdefault(k, {"desc": "", "builtin": 1, "sort": 0})

    buckets, head = {}, []
    for k, v in sorted(cnt.items(), key=lambda x: -x[1]):
        base = k.split("·")[0]
        if base not in buckets:
            buckets[base] = []
            head.append(base)
        buckets[base].append({"name": k, "total": v, **reg[k]})
    # 登记表里词数为 0 的自建话题，排到最后
    for name, meta in reg.items():
        if name not in cnt:
            buckets.setdefault(name, []).append({"name": name, "total": 0, **meta})
            if name not in head:
                head.append(name)
    themes = [t for base in head for t in buckets[base]]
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
        "WHERE ','||theme||',' LIKE ? ORDER BY word COLLATE NOCASE", ("%," + name + ",%",))
    if name.startswith("镜像词"):
        items = _order_by_mirror_pair(db, items)
    exists = db.execute("SELECT 1 FROM themes WHERE name=? COLLATE NOCASE", (name,)).fetchone()
    if not exists and not items:
        return jsonify({"ok": False, "msg": "没有这个主题"}), 404
    reg = db.execute("SELECT desc, builtin FROM themes WHERE name=? COLLATE NOCASE", (name,)).fetchone()
    desc = reg["desc"] if reg else ""
    builtin = bool(reg["builtin"]) if reg else True
    return jsonify({"ok": True, "theme": name, "total": len(items),
                    "desc": desc, "builtin": builtin, "words": items})


def _theme_names(db, name):
    """话题名是否登记在表（words.theme 历史遗留名字兜底认一次）。"""
    if db.execute("SELECT 1 FROM themes WHERE name=? COLLATE NOCASE", (name,)).fetchone():
        return True
    return db.execute(
        "SELECT 1 FROM words WHERE ','||theme||',' LIKE ? LIMIT 1",
        ("%," + name + ",%",)).fetchone() is not None


@app.route("/api/themes", methods=["POST"])
@login_required
def api_create_theme():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    desc = (data.get("desc") or "").strip()
    if not name:
        return jsonify({"ok": False, "msg": "话题名不能为空"}), 400
    if len(name) > 40:
        return jsonify({"ok": False, "msg": "话题名太长（40 字以内）"}), 400
    db = dbm.get_db()
    if db.execute("SELECT 1 FROM themes WHERE name=? COLLATE NOCASE", (name,)).fetchone():
        return jsonify({"ok": False, "msg": "这个话题已经存在"}), 409
    db.execute("INSERT INTO themes(name, desc, builtin) VALUES (?,?,0)", (name, desc))
    db.commit()
    return jsonify({"ok": True, "name": name})


@app.route("/api/theme/<path:name>", methods=["PUT"])
@login_required
def api_update_theme(name):
    data = request.get_json(silent=True) or {}
    db = dbm.get_db()
    if not _theme_names(db, name):
        return jsonify({"ok": False, "msg": "没有这个话题"}), 404
    new_name = (data.get("name") or "").strip()
    desc = (data.get("desc") or "").strip()
    target = name
    if new_name and new_name != name:
        if len(new_name) > 40:
            return jsonify({"ok": False, "msg": "话题名太长（40 字以内）"}), 400
        if db.execute("SELECT 1 FROM themes WHERE name=? COLLATE NOCASE AND name<>?",
                      (new_name, name)).fetchone():
            return jsonify({"ok": False, "msg": "新话题名已被占用"}), 409
        for r in db.execute("SELECT id, theme FROM words WHERE COALESCE(theme,'')<>''"):
            parts = [new_name if p.strip() == name else p.strip() for p in (r["theme"] or "").split(",")]
            parts = [p for p in parts if p]
            db.execute("UPDATE words SET theme=? WHERE id=?", (",".join(dict.fromkeys(parts)), r["id"]))
        for r in db.execute("SELECT word_id, themes FROM theme_overrides WHERE COALESCE(themes,'')<>''"):
            parts = [new_name if p.strip() == name else p.strip() for p in (r["themes"] or "").split(",")]
            parts = [p for p in parts if p]
            db.execute("UPDATE theme_overrides SET themes=? WHERE word_id=?",
                       (",".join(dict.fromkeys(parts)), r["word_id"]))
        db.execute("UPDATE themes SET name=? WHERE name=?", (new_name, name))
        target = new_name
    db.execute("UPDATE themes SET desc=? WHERE name=?", (desc, target))
    db.commit()
    return jsonify({"ok": True, "name": target})


@app.route("/api/theme/<path:name>", methods=["DELETE"])
@login_required
def api_delete_theme(name):
    db = dbm.get_db()
    if not _theme_names(db, name):
        return jsonify({"ok": False, "msg": "没有这个话题"}), 404
    for r in db.execute("SELECT id, theme FROM words WHERE ','||theme||',' LIKE ?", ("%," + name + ",%",)):
        parts = [p.strip() for p in (r["theme"] or "").split(",") if p.strip() != name]
        db.execute("UPDATE words SET theme=? WHERE id=?", (",".join(parts), r["id"]))
    for r in db.execute("SELECT word_id, themes FROM theme_overrides WHERE ','||themes||',' LIKE ?",
                        ("%," + name + ",%",)):
        parts = [p.strip() for p in (r["themes"] or "").split(",") if p.strip() != name]
        db.execute("UPDATE theme_overrides SET themes=? WHERE word_id=?",
                   (",".join(parts), r["word_id"]))
    db.execute("DELETE FROM themes WHERE name=?", (name,))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/theme/<path:name>/words", methods=["PUT"])
@login_required
def api_theme_words(name):
    data = request.get_json(silent=True) or {}
    words = data.get("words") or []
    mode = data.get("mode") or "add"
    db = dbm.get_db()
    if not _theme_names(db, name):
        return jsonify({"ok": False, "msg": "没有这个话题"}), 404
    added = removed = 0
    for w in words:
        w = (w or "").strip()
        if not w:
            continue
        row = db.execute("SELECT id, theme FROM words WHERE word=? COLLATE NOCASE", (w,)).fetchone()
        if not row:
            continue
        parts = [p.strip() for p in (row["theme"] or "").split(",") if p.strip()]
        if mode == "add":
            if name not in parts:
                parts.append(name)
                db.execute("UPDATE words SET theme=? WHERE id=?", (",".join(parts), row["id"]))
                added += 1
        else:
            if name in parts:
                parts = [p for p in parts if p != name]
                db.execute("UPDATE words SET theme=? WHERE id=?", (",".join(parts), row["id"]))
                removed += 1
        _save_theme_override(db, row["id"], parts)
    db.commit()
    return jsonify({"ok": True, "added": added, "removed": removed})


def _order_by_mirror_pair(db, items):
    """把同一个镜像组里的词排在一起。

    镜像词是按对记的（dog ↔ god、drawer ↔ reward），但按字母序排会两两拆散：
    dog 后面跟着 doom、drawer、edit……要翻好几屏才能找到 god。
    这里按 similar_groups 里的「镜像词 · 倒读成词」组重排：组内按 ord（谁先读谁），
    组和组之间按组首词的字母序，没有镜像组的词沉到最后、保持原来的字母序。
    """
    mate = {}
    head = {}
    size = {}
    for r in db.execute(
            "SELECT sg.id AS gid, sw.word, sw.ord FROM similar_groups sg "
            "JOIN similar_words sw ON sw.group_id = sg.id "
            "WHERE sg.reason LIKE '镜像词%' ORDER BY sg.id, sw.ord"):
        w = (r["word"] or "").lower()
        mate[w] = (r["gid"], r["ord"])
        size[r["gid"]] = size.get(r["gid"], 0) + 1
        if r["ord"] == 0:
            head[r["gid"]] = w

    # are / bats / pets 不在词库里，对应的 are-era、bats-stab、pets-step 只剩半个，
    # 数一下每个组在这个话题里露了几张脸，凑不齐的排到完整对后面，免得开篇就是孤零零一个词
    seen = {}
    for it in items:
        m = mate.get((it["word"] or "").lower())
        if m:
            seen[m[0]] = seen.get(m[0], 0) + 1

    def key(it):
        w = (it["word"] or "").lower()
        m = mate.get(w)
        if not m:
            return (2, "", 0, w)          # 没配对：沉底，保持字母序
        gid = m[0]
        whole = 0 if seen.get(gid, 0) >= size.get(gid, 0) else 1
        return (whole, head.get(gid, w), gid, "%03d" % m[1])

    return sorted(items, key=key)


def _clean_themes(db, arr):
    """整理编辑弹窗提交上来的话题。

    合法话题名取自 themes 登记表（内置 + 用户自建）；words.theme 里历史遗留、
    还没登进表的名字也兜底认一次。空值、重复项一并去掉，保持用户勾选的顺序。
    """
    if not isinstance(arr, list):
        return []
    valid = set()
    for r in db.execute("SELECT name FROM themes"):
        valid.add(r["name"])
    for r in db.execute("SELECT DISTINCT theme FROM words WHERE COALESCE(theme,'')<>''"):
        for p in (r["theme"] or "").split(","):
            p = p.strip()
            if p:
                valid.add(p)
    out = []
    for t in arr:
        t = (t or "").strip() if isinstance(t, str) else ""
        if t and t in valid and t not in out:
            out.append(t)
    return out


def _save_theme_override(db, wid, themes):
    """记下这个用户亲手定的话题，build_themes.py 重跑时按它回填。

    不记的话，重跑一次生成脚本，编辑弹窗里挑的分类就全被整表重算覆盖了。
    themes 为空也要记——"我就是要这个词没有话题"同样是一个决定。
    """
    db.execute(
        "INSERT INTO theme_overrides(word_id, themes, updated_at) "
        "VALUES (?,?,datetime('now','localtime')) "
        "ON CONFLICT(word_id) DO UPDATE SET themes=excluded.themes, "
        "updated_at=excluded.updated_at",
        (wid, ",".join(themes or [])))


def _mirror_synonym(db, wid, syn_word, kind, src_meaning):
    """给 A → B 的关系补一条 B → A。

    「一义多词」是双向的：在 neural 上加一个 nerve，nerve 那边也该出现 neural，
    否则只有一边看得到，图上就成了单边。补出来的那条挂在对方第一个义项上，
    对方的词群图、词条抽屉、编辑弹窗都能看到；已经存在就不重复写。
    """
    tgt = db.execute("SELECT id, word, meaning FROM words WHERE word=? COLLATE NOCASE "
                     "LIMIT 1", (syn_word,)).fetchone()
    if not tgt or tgt["id"] == wid:
        return 0
    src = db.execute("SELECT word, meaning FROM words WHERE id=?", (wid,)).fetchone()
    if not src or not (src["word"] or "").strip():
        return 0
    if db.execute("SELECT 1 FROM word_synonyms WHERE word_id=? AND lower(syn_word)=lower(?) "
                  "AND COALESCE(kind,'synonym')=?",
                  (tgt["id"], src["word"], kind)).fetchone():
        return 0
    s = db.execute("SELECT id, meaning FROM word_senses WHERE word_id=? "
                   "ORDER BY sense_no, id LIMIT 1", (tgt["id"],)).fetchone()
    db.execute(
        "INSERT INTO word_synonyms(word_id, sense_id, meaning, syn_word, syn_meaning, kind) "
        "VALUES (?,?,?,?,?,?)",
        (tgt["id"], s["id"] if s else None,
         ((s["meaning"] if s else "") or (tgt["meaning"] or "")).strip(),
         src["word"].strip(), (src_meaning or src["meaning"] or "").strip(), kind))
    return 1


def _unmirror_synonym(db, wid, syn_word, kind):
    """删一条 A → B 的同时，把 B → A 那条也删掉，不留半边。"""
    if not syn_word:
        return 0
    src = db.execute("SELECT word FROM words WHERE id=?", (wid,)).fetchone()
    if not src or not (src["word"] or "").strip():
        return 0
    cur = db.execute(
        "DELETE FROM word_synonyms WHERE lower(syn_word)=lower(?) AND COALESCE(kind,'synonym')=? "
        "AND word_id=(SELECT id FROM words WHERE word=? COLLATE NOCASE)",
        (src["word"], kind, syn_word))
    return cur.rowcount or 0


def _ensure_sense(db, wid):
    """词上了图却没有义项时，用主表的释义补第 1 个义项，并把词级近义/搭配挂上去。

    不然「加了一个近义词」没有父节点可挂：关系写进了库，图上却一个节点都不出来。
    """
    if db.execute("SELECT 1 FROM word_senses WHERE word_id=? LIMIT 1", (wid,)).fetchone():
        return None
    w = db.execute("SELECT meaning, pos FROM words WHERE id=?", (wid,)).fetchone()
    if not w or not (w["meaning"] or "").strip():
        return None
    sid = db.execute("INSERT INTO word_senses(word_id, sense_no, pos, meaning) VALUES (?,1,?,?)",
                     (wid, (w["pos"] or "").strip(), (w["meaning"] or "").strip())).lastrowid
    db.execute("UPDATE word_synonyms SET sense_id=? WHERE word_id=? AND sense_id IS NULL",
               (sid, wid))
    db.execute("UPDATE word_collocations SET sense_id=? WHERE word_id=? AND sense_id IS NULL",
               (sid, wid))
    return sid


def _replace_children(db, wid, data):
    """整体替换子表；近义词按 sense_no 挂到具体义项（sense_id 外键）。"""
    # 关系类型（严格同义 / 阅读替换 / 同类词）不在编辑表单里，重建前先记下来，
    # 否则用户点一次“保存”就会把标注全冲成 synonym
    old_kind = {}
    old_pairs = set()
    for r in db.execute(
            "SELECT syn_word, COALESCE(kind,'synonym') AS kind FROM word_synonyms WHERE word_id=?",
            (wid,)):
        sw = (r["syn_word"] or "").strip().lower()
        old_kind.setdefault(sw, r["kind"])
        old_pairs.add((sw, r["kind"]))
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
    if not sense_id_by_no:
        # 表单里没填义项（新增词只写了释义）：补一个义项出来，近义才有地方挂
        sid0 = _ensure_sense(db, wid)
        if sid0:
            sense_id_by_no[1] = sid0
    new_pairs = set()
    for it in data.get("synonyms", []):
        if not (it.get("syn_word") or "").strip():
            continue
        no = it.get("sense_no")
        try:
            no = int(no) if no not in (None, "") else None
        except (TypeError, ValueError):
            no = None
        kind = ((it.get("kind") or "").strip()
                or old_kind.get(it["syn_word"].strip().lower()) or "synonym")
        db.execute(
            "INSERT INTO word_synonyms(word_id, sense_id, meaning, syn_word, syn_meaning, kind) "
            "VALUES (?,?,?,?,?,?)",
            (wid, sense_id_by_no.get(no), (it.get("meaning") or "").strip(),
             it["syn_word"].strip(), (it.get("syn_meaning") or "").strip(), kind))
        # 一边加上，另一边也要加上（反之亦然），关系永远成对出现
        _mirror_synonym(db, wid, it["syn_word"].strip(), kind,
                        (it.get("meaning") or "").strip())
        new_pairs.add((it["syn_word"].strip().lower(), kind))
    # 这次被去掉的那些关系，把对方的镜像那条一起删掉，不留半边
    for sw, kind in old_pairs - new_pairs:
        _unmirror_synonym(db, wid, sw, kind)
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
    # 没指定义项的近义：图上没有孤立的近义圈，暂时仍挂到第 1 个义项上
    # 搭配不能这么干：下拉选了「不指定（图上单独一束）」，保存后又被拉回第 1 个义项，
    # 图上永远不会出现那一束（through 的 working through 就是这样）。留 NULL，由前端画成独立一束。
    if sense_id_by_no:
        first_sid = sense_id_by_no.get(1) or list(sense_id_by_no.values())[0]
        db.execute("UPDATE word_synonyms SET sense_id=? WHERE word_id=? AND sense_id IS NULL",
                   (first_sid, wid))


def _sim_source_set(db, wid, word):
    """这个词当前能看到的形近词全集：人工组里的成员 + 拼写邻居自动补的那一份。

    保存时要拿它和提交上来的新列表比，差集就是用户点 × 删掉的那些。"""
    s = {r["word"].lower() for r in db.execute(
        "SELECT DISTINCT sw.word FROM similar_words sw WHERE sw.group_id IN ("
        "SELECT group_id FROM similar_words WHERE word_id=? AND group_id IS NOT NULL "
        "UNION SELECT group_id FROM similar_words WHERE word=? COLLATE NOCASE "
        "AND group_id IS NOT NULL)", (wid, word)).fetchall()}
    s.discard((word or "").lower())
    s.update(w.lower() for w in _spelling_neighbors(word))
    return s


def _hide_similar(db, wid, word, gone):
    """把这一轮被删掉的形近词记进黑名单，并把对面那边也解除。

    形近有一半来自 spelling_neighbors.json 的自动补，光删组没用，必须记黑名单；
    而形近是双向的，这边删掉 work，work 那边也不该再挂着当前词，否则「解除关联」
    只解了一半，从对面点回来又出现了。"""
    for w in gone:
        if not w or w.lower() == (word or "").lower():
            continue
        db.execute("INSERT OR IGNORE INTO similar_hidden(word_id, word) VALUES (?,?)",
                   (wid, w.lower()))
        ow = db.execute("SELECT id FROM words WHERE word=? COLLATE NOCASE LIMIT 1",
                        (w,)).fetchone()
        if not ow:
            continue
        oid = ow["id"]
        for g in db.execute(
                "SELECT DISTINCT group_id FROM similar_words WHERE word_id=? "
                "AND group_id IS NOT NULL", (oid,)).fetchall():
            db.execute("DELETE FROM similar_words WHERE group_id=? AND lower(word)=lower(?)",
                       (g["group_id"], word))
            if not db.execute("SELECT 1 FROM similar_words WHERE group_id=?",
                              (g["group_id"],)).fetchone():
                db.execute("DELETE FROM similar_groups WHERE id=?", (g["group_id"],))
        db.execute("INSERT OR IGNORE INTO similar_hidden(word_id, word) VALUES (?,?)",
                   (oid, word.lower()))


def _replace_similar(db, wid, word, items):
    """形近词组：把「这个词的形近词」整体重写进它所在的主组。

    similar_words 是「组」结构，一组被多个词共享，所以这里动的是组而不是孤立行：
    1) 以该词所在的最小 group_id 为主组；组内除自己之外的成员按提交顺序重写；
    2) 该词若同时散落在其他组（历史数据里存在），保存时把它从那些组里摘出来，
       让它最终只属于一个组 —— 否则「删掉的词又冒出来」；
    3) 形近还有一半来自 data/spelling_neighbors.json 的自动补（work 就是 housework
       的拼写邻居），光删组没用，所以这次被删掉的词同时记进 similar_hidden 黑名单，
       加载时跳过 —— 这样点 × 才是真的删掉。
    """
    if items is None:
        return
    before_sim = _sim_source_set(db, wid, word)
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
            # 这个词没有任何人工组，形近全靠拼写邻居自动补。用户把它们全删了：
            # 没有组可重写，但黑名单必须照记，否则下次加载拼写邻居又补回来，
            # 表现就是「点了保存、提示成功，可词还在」。
            _hide_similar(db, wid, word, before_sim)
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
        other = db.execute("SELECT id, meaning, phonetic, pos FROM words "
                           "WHERE word=? COLLATE NOCASE LIMIT 1", (w,)).fetchone()
        # 编辑弹窗里释义/音标是可选项，留空就沿用词库那份，别把已有意思冲成空白
        mean = (it.get("meaning") or "").strip() or ((other["meaning"] or "").strip() if other else "")
        phon = (it.get("phonetic") or "").strip() or ((other["phonetic"] or "").strip() if other else "")
        pos = (it.get("pos") or "").strip() or ((other["pos"] or "").strip() if other else "")
        db.execute(
            "INSERT INTO similar_words(group_id, word_id, word, phonetic, pos, meaning, ord) "
            "VALUES (?,?,?,?,?,?,?)",
            (gid, other["id"] if other else None, w, phon, pos, mean, i))

    # 这次删掉的（原来有、现在没有）进黑名单；还留着的从黑名单里放出来
    after_sim = {c["word"].strip().lower() for c in clean}
    _hide_similar(db, wid, word, before_sim - after_sim)
    for w in after_sim:
        db.execute("DELETE FROM similar_hidden WHERE word_id=? AND lower(word)=lower(?)", (wid, w))


@app.route("/api/word", methods=["POST"])
@login_required
def api_add_word():
    data = request.get_json(silent=True) or {}
    word = (data.get("word") or "").strip()
    meaning = (data.get("meaning") or "").strip()
    if not word or not meaning:
        return jsonify({"ok": False, "msg": "单词和释义不能为空"}), 400#400客户端200成功300重定向500服务器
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
    themes = _clean_themes(db, data.get("themes"))
    if "themes" in data:
        db.execute("UPDATE words SET theme=? WHERE id=?", (",".join(themes), wid))
        _save_theme_override(db, wid, themes)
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
    # level：表单里明明白白传了这个字段（哪怕传的是空串）就按传的来 ——
    # 以前空串一律当成「没填」沿用旧值，用户把等级清掉、点保存，回来还是「考研」，
    # 跟形近词那种「删了又回来」是同一类毛病。真的没传这个字段才沿用。
    old_level = db.execute("SELECT level FROM words WHERE id=?", (wid,)).fetchone()["level"] or ""
    new_level = (data.get("level") or "").strip() if "level" in data else old_level
    db.execute(
        "UPDATE words SET word=?, phonetic=?, pos=?, meaning=?, example=?, example_zh=?, "
        "level=? WHERE id=?",
        (word, (data.get("phonetic") or "").strip(), (data.get("pos") or "").strip(),
         meaning, (data.get("example") or "").strip(),
         (data.get("example_zh") or "").strip(), new_level, wid))
    # 话题分类：编辑弹窗里勾选的那些。传 null / 不传表示"这次不动话题"，
    # 传空数组才是"清空话题"，两者要能区分开
    if "themes" in data:
        picked = _clean_themes(db, data.get("themes"))
        db.execute("UPDATE words SET theme=? WHERE id=?", (",".join(picked), wid))
        _save_theme_override(db, wid, picked)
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
        "WHERE sense_id=? ORDER BY syn_word COLLATE NOCASE, id", (sid,))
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
    # 反向那条一起写：在 A 上加 B，B 的图上也要出现 A
    _mirror_synonym(db, s["word_id"], syn, kind, s["meaning"])
    db.commit()
    return jsonify({"ok": True, "id": cur.lastrowid})


@app.route("/api/synonym/<int:sid>", methods=["DELETE"])
@login_required
def api_del_synonym(sid):
    db = dbm.get_db()
    row = db.execute("SELECT word_id, syn_word, COALESCE(kind,'synonym') AS kind "
                     "FROM word_synonyms WHERE id=?", (sid,)).fetchone()
    db.execute("DELETE FROM word_synonyms WHERE id=?", (sid,))
    # 关系成对存，删一边就把对面那条一起删掉
    if row:
        _unmirror_synonym(db, row["word_id"], row["syn_word"], row["kind"])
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
        "WHERE wa.affix_id=? ORDER BY w.word COLLATE NOCASE LIMIT ? OFFSET ?",
        (aid, size, (page - 1) * size))
    saved = saved_set(current_user_id(), [r["id"] for r in items])
    return jsonify({"ok": True, "affix": dict(affix), "total": total, "page": page,
                    "pages": max(1, (total + size - 1) // size),
                    "items": [word_light(r, saved) for r in items]})


# ---------------------------------------------------------------------
# 作文句式：写作用的结构句、书信套语、高频词块
# ---------------------------------------------------------------------
WRITING_CATS = ["开篇", "列举递进", "转折对比", "归纳收尾", "书信套语", "书信动词", "高频词块"]

# 功能词不进标签：you / that / will 这些词库里确实收了，但挂在句式下面只会添乱，
# 一条句式底下真正值得点的是实词（writing / doubt / consideration 这种）
WRITING_STOP = set("""
a an the and or but if of to in on at for from with by as
is are was were be been being am do does did done doing
have has had having will would shall should can could may might must need
not no so than that this these those it its they them their there here
you your yours we our ours us he him his she her hers i me my mine
who whom whose which what when where why how
all any some each every both few many much more most other another such own same
too very just also only then once up down out off over under again further
about into onto upon within without through during before after above below
between among against along across behind beyond toward towards per via
""".split())


def _writing_words(db, cat, phrase, example):
    """句子里出现的库内实词（3 字母以上、不在功能词表里），存成逗号串。

    不手填：一句里到底有几个词在库里，得跟 words 表比过才算数。
    页面上拿这些拼写去查，查得到就变成可点的 chip，查不到就只是普通文字。
    最多留 6 个——一条句式挂十几个标签，反而没法看。
    """
    vocab = {r[0].lower() for r in db.execute("SELECT word FROM words")}
    out = []
    for t in re.findall(r"[A-Za-z]{3,}", (phrase or "") + " " + (example or "")):
        t = t.lower()
        if t in vocab and t not in out and t not in WRITING_STOP:
            out.append(t)
    return ",".join(out[:6])


def _writing_clean(data):
    """收紧前端传来的字段：分类只认白名单，句式不能空。"""
    cat = (data.get("cat") or "").strip()
    if cat not in WRITING_CATS:
        return None, "分类只能是：" + "、".join(WRITING_CATS)
    phrase = (data.get("phrase") or "").strip()
    if not phrase:
        return None, "句式不能为空"
    return {
        "cat": cat,
        "phrase": phrase,
        "meaning": (data.get("meaning") or "").strip(),
        "example": (data.get("example") or "").strip(),
        "example_zh": (data.get("example_zh") or "").strip(),
        "note": (data.get("note") or "").strip(),
    }, None


@app.route("/api/writing")
@login_required
def api_writing():
    """作文句式：按「写作时取用顺序」分组，组内按字母序。"""
    db = dbm.get_db()
    rows = [dict(r) for r in db.execute("SELECT * FROM writing_phrases")]
    for r in rows:
        r["word_list"] = [w for w in (r.get("words") or "").split(",") if w]
    cats = []
    for cat in WRITING_CATS:
        items = sorted([r for r in rows if r["cat"] == cat],
                       key=lambda x: x["phrase"].lower())
        if items:
            cats.append({"name": cat, "total": len(items), "items": items})
    rest = sorted([r for r in rows if r["cat"] not in WRITING_CATS],
                  key=lambda x: x["phrase"].lower())
    if rest:
        cats.append({"name": "其他", "total": len(rest), "items": rest})
    return jsonify({"ok": True, "total": len(rows), "cats": cats,
                    "cat_order": WRITING_CATS})


@app.route("/api/writing", methods=["POST"])
@login_required
def api_writing_add():
    db = dbm.get_db()
    data = request.get_json(silent=True) or {}
    item, err = _writing_clean(data)
    if err:
        return jsonify({"ok": False, "msg": err}), 400
    pid = db.execute(
        "INSERT INTO writing_phrases(cat,phrase,meaning,example,example_zh,note,words,created_by) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (item["cat"], item["phrase"], item["meaning"], item["example"], item["example_zh"],
         item["note"], _writing_words(db, item["cat"], item["phrase"], item["example"]),
         current_user_id())).lastrowid
    db.commit()
    return jsonify({"ok": True, "id": pid})


@app.route("/api/writing/<int:pid>", methods=["PUT"])
@login_required
def api_writing_update(pid):
    db = dbm.get_db()
    row = db.execute("SELECT id FROM writing_phrases WHERE id=?", (pid,)).fetchone()
    if not row:
        return jsonify({"ok": False, "msg": "这条句式不存在"}), 404
    data = request.get_json(silent=True) or {}
    item, err = _writing_clean(data)
    if err:
        return jsonify({"ok": False, "msg": err}), 400
    db.execute(
        "UPDATE writing_phrases SET cat=?, phrase=?, meaning=?, example=?, example_zh=?, "
        "note=?, words=? WHERE id=?",
        (item["cat"], item["phrase"], item["meaning"], item["example"], item["example_zh"],
         item["note"], _writing_words(db, item["cat"], item["phrase"], item["example"]), pid))
    db.commit()
    return jsonify({"ok": True, "id": pid})


@app.route("/api/writing/<int:pid>", methods=["DELETE"])
@login_required
def api_writing_delete(pid):
    db = dbm.get_db()
    cur = db.execute("DELETE FROM writing_phrases WHERE id=?", (pid,))
    db.commit()
    if not cur.rowcount:
        return jsonify({"ok": False, "msg": "这条句式不存在"}), 404
    return jsonify({"ok": True})


# ---------------------------------------------------------------------
# 阅读同义替换：一张中文义项 → 一串英文说法的对照表
# 和话题（动物、植物、自然）不是同一层：话题是"文章讲什么"，这里是"同一个意思
# 有多少种说法"，阅读题里就是 paraphrase 的对照。所以组名不设白名单——
# 手抄的表随时会多出一行（"危急"就是最后补的），只校验非空和长度。
# ---------------------------------------------------------------------
SYN_CAT_MAX = 10
SYN_TONES = ("褒", "中", "贬", "连", "僻", "短")


def _rs_clean(db, data):
    cat = (data.get("cat") or "").strip()
    term = (data.get("term") or "").strip()
    if not cat:
        return None, "分类不能为空"
    if len(cat) > SYN_CAT_MAX:
        return None, "分类名最多 %d 个字" % SYN_CAT_MAX
    if not term:
        return None, "英文词不能为空"
    tone = (data.get("tone") or "").strip()
    if tone and tone not in SYN_TONES:
        return None, "语气只能是 褒 / 中 / 贬 / 连 / 僻（熟词僻义）/ 短（短语翻译）"
    wid = None
    row = db.execute("SELECT id FROM words WHERE word=? COLLATE NOCASE", (term,)).fetchone()
    if row:
        wid = row["id"]
    return {"cat": cat, "term": term,
            "zh": (data.get("zh") or "").strip(),
            "note": (data.get("note") or "").strip(),
            "tone": tone,
            "word_id": wid}, None


@app.route("/api/reading-syn")
@login_required
def api_reading_syn():
    """按中文义项分组、组内按字母序；组的先后由前端按拼音排（和后端没关系）。

    tone 是语气（褒 / 中 / 贬 / 连），按钮上的数字按全量算，不受 ?tone= 影响，
    否则一切换按钮数字就跟着变，看不出还剩多少。
    """
    db = dbm.get_db()
    rows = [dict(r) for r in db.execute(
        "SELECT id, cat, term, zh, note, tone, word_id FROM reading_synonyms")]
    tones = {}
    for r in rows:
        k = r.get("tone") or ""
        tones[k] = tones.get(k, 0) + 1
    want = (request.args.get("tone") or "").strip()
    if want:
        rows = [r for r in rows if (r.get("tone") or "") == want]
    by = {}
    for r in rows:
        by.setdefault(r["cat"], []).append(r)
    cats = []
    for name, items in by.items():
        items.sort(key=lambda x: x["term"].lower())
        cats.append({"name": name, "total": len(items), "items": items})
    return jsonify({"ok": True, "total": len(rows), "cats": cats, "tones": tones})


@app.route("/api/reading-syn", methods=["POST"])
@login_required
def api_reading_syn_add():
    db = dbm.get_db()
    item, err = _rs_clean(db, request.get_json(silent=True) or {})
    if err:
        return jsonify({"ok": False, "msg": err}), 400
    pid = db.execute(
        "INSERT INTO reading_synonyms(cat, term, zh, note, tone, word_id) VALUES (?,?,?,?,?,?)",
        (item["cat"], item["term"], item["zh"], item["note"], item["tone"], item["word_id"])).lastrowid
    db.commit()
    return jsonify({"ok": True, "id": pid})


@app.route("/api/reading-syn/<int:pid>", methods=["PUT"])
@login_required
def api_reading_syn_update(pid):
    db = dbm.get_db()
    if not db.execute("SELECT id FROM reading_synonyms WHERE id=?", (pid,)).fetchone():
        return jsonify({"ok": False, "msg": "这条不存在"}), 404
    item, err = _rs_clean(db, request.get_json(silent=True) or {})
    if err:
        return jsonify({"ok": False, "msg": err}), 400
    db.execute("UPDATE reading_synonyms SET cat=?, term=?, zh=?, note=?, tone=?, word_id=? WHERE id=?",
               (item["cat"], item["term"], item["zh"], item["note"], item["tone"],
                item["word_id"], pid))
    db.commit()
    return jsonify({"ok": True, "id": pid})


@app.route("/api/reading-syn/<int:pid>", methods=["DELETE"])
@login_required
def api_reading_syn_delete(pid):
    db = dbm.get_db()
    cur = db.execute("DELETE FROM reading_synonyms WHERE id=?", (pid,))
    db.commit()
    if not cur.rowcount:
        return jsonify({"ok": False, "msg": "这条不存在"}), 404
    return jsonify({"ok": True})


# ---------------------------------------------------------------------
# 义项 → 近义候选：按中文释义落在同一个语义簇来配
# ---------------------------------------------------------------------
@app.route("/api/sense-suggest")
@login_required
def api_sense_suggest():
    """给一个义项释义，找全库里跟它同义的说法。

    近义表是从朗文按英文词条抓的，只覆盖当年抓到的那个义项；后来补的义项
    （fashion 的「制定」）一个近义都没有，syn_meaning 里也查不到「制定」两个字。
    所以改用 data/zh_syn_clusters.json 的中文语义簇：两条例项的释义落在同一组
    就算近义，fashion「制定」于是能连上 formulate「规划、制订」、draft「起草」。
    """
    meaning = (request.args.get("meaning") or "").strip()
    wid = request.args.get("wid", type=int)
    limit = request.args.get("limit", type=int) or 8
    limit = max(1, min(limit, 12))
    if len(meaning) < 2:
        return jsonify({"ok": True, "items": [], "groups": [],
                        "msg": "先把这个义项的释义填上"})
    gs = zh_syn.groups(meaning)
    if not gs:
        return jsonify({"ok": True, "items": [], "groups": [], "total": 0,
                        "msg": "「%s」还不在语义簇表里，这条先手动补" % meaning})

    db = dbm.get_db()
    vocab = {r["word"].lower() for r in db.execute("SELECT word FROM words")}
    rows = db.execute(
        "SELECT s.id AS sid, s.sense_no, s.meaning, s.pos, w.id AS wid, w.word "
        "FROM word_senses s JOIN words w ON w.id = s.word_id").fetchall()
    hits = []
    for r in rows:
        if wid and r["wid"] == wid:
            continue          # 不给自己配自己
        if zh_syn.is_inflection(r["word"], vocab):
            continue          # policies / getting 这种变形不当近义
        shared = zh_syn.groups(r["meaning"]) & gs
        if not shared:
            continue
        hits.append({"word": r["word"], "pos": r["pos"] or "",
                     "meaning": r["meaning"] or "", "sense_no": r["sense_no"],
                     "wid": r["wid"], "shared": len(shared)})
    # 同簇命中越多越贴；短的通常就是本义，排前面；再按字母序，保证每次结果一样
    hits.sort(key=lambda x: (-x["shared"], len(x["meaning"]), x["word"].lower()))
    return jsonify({"ok": True, "meaning": meaning,
                    "groups": [zh_syn.group_terms(g) for g in sorted(gs)],
                    "total": len(hits), "items": hits[:limit]})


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
        for it in items:
            sp = _contain_split(word, it["word"])
            if sp:
                it["split"] = sp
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
        for it in computed:
            sp = _contain_split(word, it["word"])
            if sp:
                it["split"] = sp
    # 拼写索引里的邻居也要摆出来：搜 end 只给编辑距离那几个（ear / eat / ebb）太没用了，
    # legend / agenda / gender 这些「字面包含」的才是真该看见的
    related = []
    have = {x["word"].lower() for gp in groups for x in gp["words"]}
    have |= {x["word"].lower() for x in computed}
    want = [w for w in _spelling_neighbors(word) if w.lower() not in have][:12]
    if want:
        marks = ",".join("?" * len(want))
        found = {r["word"].lower(): r for r in all_rows(
            "SELECT id, word, phonetic, pos, meaning FROM words "
            "WHERE word COLLATE NOCASE IN (%s)" % marks, want)}
        for w in want:
            r2 = found.get(w.lower())
            if not r2:
                continue
            it = {"word": r2["word"], "word_id": r2["id"], "phonetic": r2["phonetic"] or "",
                  "pos": r2["pos"] or "", "meaning": r2["meaning"] or ""}
            sp = _contain_split(word, it["word"])
            if sp:
                it["split"] = sp
            related.append(it)
    return jsonify({"ok": True, "word": word, "groups": groups,
                    "computed": computed, "related": related})


@app.route("/api/similar_groups")
@login_required
def api_similar_groups():
    """形近词组总览：分页返回组 + 组内词，供"形近词"页直接铺卡片。"""
    db = dbm.get_db()
    try:
        page = max(1, int(request.args.get("page", 1)))
        size = min(3000, max(6, int(request.args.get("size", 16))))
    except ValueError:
        page, size = 1, 16
    # 只返回"两个词及以上"的组：单成员组没有比较意义，展示成"1 词"卡片是噪音
    MIN_MEMBERS = ("(SELECT COUNT(*) FROM similar_words sw2 "
                   "WHERE sw2.group_id = g.id) >= 2")
    total = db.execute(
        "SELECT COUNT(*) FROM similar_groups g WHERE " + MIN_MEMBERS).fetchone()[0]
    # 按组内第一个词的字母排（A→Z），前端据此分字母段；空组沉到最后
    groups = all_rows(
        "SELECT g.id, g.reason, "
        "  COALESCE((SELECT sw.word FROM similar_words sw "
        "            WHERE sw.group_id = g.id ORDER BY sw.ord LIMIT 1), '') AS head "
        "FROM similar_groups g WHERE " + MIN_MEMBERS +
        " ORDER BY lower(head) = '', lower(head), g.id "
        "LIMIT ? OFFSET ?",
        (size, (page - 1) * size))
    for gp in groups:
        gp["words"] = all_rows(
            "SELECT word, word_id, phonetic, pos, meaning FROM similar_words "
            "WHERE group_id=? ORDER BY ord", (gp["id"],))
    return jsonify({"ok": True, "total": total, "page": page,
                    "pages": max(1, (total + size - 1) // size), "groups": groups})


@app.route("/api/contain")
@login_required
def api_contain():
    """词形拆解：把「一个词包着另一个词」的关系摊开成 leg + end 这样的式子。

    legend / agenda / gender 这种字面包含、语义无关的词不剔除——正好用来看构词结构：
    能拆成两个词的（week + end）、能拆成词加词缀的（end + ing）、拆不开的（ag + end + a）。
    """
    idx = _load_contains()
    q = (request.args.get("q") or "").strip().lower()
    one_word = (request.args.get("short") or "").strip().lower()
    nature = (request.args.get("type") or "").strip()
    rows_out, pairs = [], 0
    for short in sorted(idx, key=lambda s: (s.lower(), s)):
        if one_word and short != one_word:
            continue
        if q and q not in short and not any(q in r["w"].lower() for r in idx[short].values()):
            continue
        items = sorted(idx[short].values(), key=lambda r: r["w"].lower())
        if nature and nature != "all":
            items = [r for r in items if r["type"] == nature]
        if not items:
            continue
        pairs += len(items)
        rows_out.append({
            "short": short,
            "items": [{"word": r["w"], "type": r["type"], "pos": r["pos"],
                       "parts": [p for p in (r["pre"], short, r["post"]) if p],
                       "formula": " + ".join(p for p in (r["pre"], short, r["post"]) if p)}
                      for r in items]})
    return jsonify({"ok": True, "shorts": len(rows_out), "pairs": pairs,
                    "groups": rows_out})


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
        "WHERE " + " AND ".join(where) + " ORDER BY w.word COLLATE NOCASE", args)
    counts = {r["status"]: r["c"] for r in all_rows(
        "SELECT status, COUNT(*) AS c FROM user_words WHERE user_id=? GROUP BY status", (uid,))}
    counts["all"] = sum(counts.values())
    return jsonify({"ok": True, "items": items, "counts": counts})


@app.route("/api/book.csv")
@login_required
def api_book_csv():
    """把「我的单词本」导成 CSV：Excel 直接双击打开，带 BOM 防中文乱码。"""
    uid = current_user_id()
    rows = all_rows(
        "SELECT w.word, w.phonetic, w.pos, w.meaning, uw.status, uw.starred, uw.added_at "
        "FROM user_words uw JOIN words w ON w.id=uw.word_id "
        "WHERE uw.user_id=? ORDER BY w.word COLLATE NOCASE", (uid,))
    label = {"new": "新词", "learning": "学习中", "mastered": "已掌握"}
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["单词", "音标", "词性", "释义", "状态", "收藏", "加入时间"])
    for r in rows:
        writer.writerow([r["word"], r["phonetic"] or "", r["pos"] or "", r["meaning"] or "",
                         label.get(r["status"], r["status"] or ""),
                         "是" if r["starred"] else "否", r["added_at"] or ""])
    data = ("\ufeff" + buf.getvalue()).encode("utf-8")      # BOM：Excel 打开不乱码
    resp = make_response(data)
    resp.headers["Content-Type"] = "text/csv; charset=utf-8"
    resp.headers["Content-Disposition"] = "attachment; filename=wordnest-book.csv"
    resp.headers["Cache-Control"] = "no-store"
    return resp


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


# 发音缓存目录：data/audio/us/*.mp3、data/audio/uk/*.mp3，第一次点才去取，之后走本地文件
AUDIO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "audio")
AUDIO_TTL = 30 * 24 * 3600


@app.route("/api/audio/<path:word>")
def api_audio(word):
    """单词发音（英音 accent=uk / 美音 accent=us，默认美音）。

    本地没有就走有道词典的发音接口取一次，落盘到 data/audio/<accent>/<word>.mp3，
    以后直接发文件。取不到就返回 404，前端会退回浏览器自带的 speechSynthesis，
    所以断网时点一下也不会毫无反应。
    """
    text = (word or "").strip()
    if not text or len(text) > 80:
        return "", 404
    if not re.fullmatch(r"[A-Za-z][A-Za-z' .\-]{0,79}", text):   # 只拿它去拼发音接口，别的字符直接拒
        return "", 404
    accent = "uk" if (request.args.get("accent") or "").strip().lower() in (
        "uk", "gb", "英", "英音") else "us"
    safe = re.sub(r"[^a-z0-9\-]+", "_", text.lower()).strip("_") or "x"
    folder = os.path.join(AUDIO_DIR, accent)
    path = None
    for ext in ("mp3", "wav"):          # 有道的词条有的是 mp3、有的是 wav，两种都认
        p = os.path.join(folder, safe + "." + ext)
        if os.path.exists(p):
            path = p
            break
    if path is None:
        os.makedirs(folder, exist_ok=True)
        url = "https://dict.youdao.com/dictvoice?type=%d&audio=%s" % (
            1 if accent == "uk" else 2, urllib.parse.quote(text))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                data = r.read()
        except Exception:
            data = b""
        if not data:
            return "", 404
        # 按文件头判断真实格式：RIFF 是 wav，其余按 mp3
        ext = "wav" if data[:4] == b"RIFF" else "mp3"
        path = os.path.join(folder, safe + "." + ext)
        tmp = path + ".part"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    resp = send_file(path, mimetype="audio/wav" if path.endswith(".wav") else "audio/mpeg",
                     conditional=True)
    resp.headers["Cache-Control"] = "public, max-age=%d" % AUDIO_TTL
    return resp


@app.route("/api/def/<path:word>")
@login_required
def api_def(word):
    word = (word or "").strip().lower()
    if not word:
        return jsonify({"ok": False, "msg": "单词为空"}), 400
    # 只放行像英文词条的东西：挡住 ../etc/passwd、引号、控制字符这类拼进来的路径
    if not re.fullmatch(r"[a-z][a-z' .\-]{0,40}", word):
        return jsonify({"ok": False, "msg": "不是合法的英文词条"}), 400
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