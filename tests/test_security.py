# -*- coding: utf-8 -*-
"""安全回归：响应头、Cookie 属性、写接口来源校验、路径参数、页码钳制、登录限速。"""
import os

HDR = {"X-Requested-With": "XMLHttpRequest"}


def test_security_headers(client):
    r = client.get("/api/overview")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert "Referrer-Policy" in r.headers
    assert "no-store" in r.headers["Cache-Control"]    # 学习记录不进浏览器缓存
    # 页面也带，不只是接口
    r2 = client.get("/")
    assert r2.headers["X-Content-Type-Options"] == "nosniff"


def test_demo_login_can_be_disabled(client, monkeypatch):
    monkeypatch.setenv("WORDNEST_DEMO", "0")
    assert client.get("/demo").status_code == 404
    monkeypatch.setenv("WORDNEST_DEMO", "1")
    assert client.get("/demo").status_code == 302


def test_session_cookie_flags(anon):
    r = anon.post("/login", data={"username": "26101720725", "password": "26101720725"})
    cookie = r.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie          # JS 读不到
    assert "SameSite=Lax" in cookie      # 跨站 POST 不带会话


def test_write_from_foreign_origin_blocked(client):
    r = client.post("/api/book", json={"word_id": 1},
                    headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and r.is_json


def test_write_with_custom_header_allowed(client):
    r = client.post("/api/book", json={"word_id": 6697, "action": "remove"}, headers=HDR)
    assert r.status_code == 200


def test_write_from_same_origin_allowed(client):
    r = client.post("/api/book", json={"word_id": 6697, "action": "remove"},
                    headers={"Origin": "http://localhost"})
    assert r.status_code == 200


def test_def_rejects_non_word(client):
    r = client.get("/api/def/../etc/passwd")
    assert r.status_code == 400 and r.is_json


def test_audio_rejects_symbols(client):
    r = client.get("/api/audio/%3Cscript%3E")
    assert r.status_code == 404


def test_page_is_clamped(client):
    j = client.get("/api/words", query_string={"page": 99999, "size": 24}).get_json()
    assert j["page"] == j["pages"]
    assert j["items"]                      # 不再是一屏空列表


def test_login_throttle(app):
    import app as appmod
    appmod.reset_login_throttle()
    try:
        c = app.test_client()
        codes = [c.post("/login", data={"username": "26101720725", "password": "bad-pass"}).status_code
                 for _ in range(appmod.LOGIN_MAX_FAILS + 1)]
        assert codes[-1] == 429
        assert all(code == 200 for code in codes[:-1])
        # 被锁后即使用正确密码也进不来，窗口过了才恢复
        r = c.post("/login", data={"username": "26101720725", "password": "26101720725"})
        assert r.status_code == 429
    finally:
        appmod.reset_login_throttle()


def test_register_rejects_bad_username(app):
    import app as appmod
    appmod.reset_register_throttle()
    c = app.test_client()
    r = c.post("/register", data={"username": "<script>alert(1)</script>",
                                  "password": "abcdef", "confirm": "abcdef"})
    assert r.status_code == 200                      # 回注册页带错误提示，不是 500
    import os, sqlite3
    conn = sqlite3.connect(os.environ["WORDS_DB"])
    assert not conn.execute("SELECT 1 FROM users WHERE username LIKE '%script%'").fetchone()
    conn.close()


def test_register_rate_limited(app):
    import app as appmod
    appmod.reset_register_throttle()
    try:
        c = app.test_client()
        for i in range(appmod.REGISTER_MAX):
            r = c.post("/register", data={"username": "zreg%d" % i,
                                          "password": "abcdef", "confirm": "abcdef"})
            assert r.status_code == 302          # 注册成功跳登录
        r = c.post("/register", data={"username": "zreg_over",
                                      "password": "abcdef", "confirm": "abcdef"})
        assert r.status_code == 429
    finally:
        appmod.reset_register_throttle()
