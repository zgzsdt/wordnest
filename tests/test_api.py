# -*- coding: utf-8 -*-
"""核心接口回归：统计、词表、词详情、图谱、错误出口。"""


def test_health(client):
    j = client.get("/api/health").get_json()
    assert j["ok"] is True and j["db"] == "ok" and j["words"] > 6000


def test_overview_counts(client):
    j = client.get("/api/overview").get_json()
    assert j["ok"] is True
    assert j["words"] > 6000
    assert j["senses"] > 7000


def test_letters(client):
    j = client.get("/api/letters").get_json()
    assert j["ok"] is True and j["total"] > 6000
    assert j["letters"]


def test_words_pagination(client):
    # 接口把 size 夹在 6~600 之间，所以一页最少 6 条
    j = client.get("/api/words", query_string={"size": 6, "page": 1}).get_json()
    assert j["ok"] is True
    assert len(j["items"]) == 6
    assert j["total"] > 6000 and j["pages"] > 1


def test_word_detail_has_senses_and_synonyms(client):
    sid = client.get("/api/search", query_string={"q": "attain"}).get_json()["items"][0]["id"]
    d = client.get("/api/word/%d" % sid).get_json()["word"]   # 详情包在 word 里
    assert d["word"] == "attain"
    assert len(d["senses"]) >= 2
    assert any(s["synonyms"] for s in d["senses"])


def test_graph_attain(client):
    j = client.get("/api/graph", query_string={"word": "attain"}).get_json()
    assert j["ok"] is True
    assert j["nodes"] and j["edges"]


def test_themes_exist(client):
    j = client.get("/api/themes").get_json()
    assert j["ok"] is True and j["total"] > 0


def test_word_detail_huge_id(client):
    # 20 位 id 超出 SQLite 整数范围，必须回 404 而不是 500
    r = client.get("/api/word/99999999999999999999")
    assert r.status_code == 404 and r.is_json


def test_api_404_is_json(client):
    r = client.get("/api/word/999999")
    assert r.status_code == 404
    assert r.is_json and r.get_json()["ok"] is False


def test_api_unknown_path_is_json(client):
    r = client.get("/api/definitely-not-here")
    assert r.status_code == 404
    assert r.is_json and r.get_json()["code"] == 404


def test_api_405_is_json(client):
    r = client.post("/api/letters")
    assert r.status_code == 405
    assert r.is_json and r.get_json()["ok"] is False


def test_html_404_is_html(client):
    r = client.get("/definitely-not-a-page")
    assert r.status_code == 404
    assert "text/html" in r.headers.get("Content-Type", "")
    # 不是 Flask 默认那行灰字，而是带品牌与导航的错误页
    body = r.get_data(as_text=True)
    assert "词巢" in body and "回首页" in body


def test_book_csv_export(client):
    r = client.get("/api/book.csv")
    assert r.status_code == 200
    assert "text/csv" in r.headers["Content-Type"]
    assert "attachment" in r.headers["Content-Disposition"]
    raw = r.get_data()
    assert raw.startswith(b"\xef\xbb\xbf")          # UTF-8 BOM，Excel 不乱码
    lines = raw.decode("utf-8-sig").splitlines()
    assert lines[0].startswith("单词,音标,词性,释义,状态,收藏")
    assert len(lines) > 1                            # 演示账号单词本不是空表
