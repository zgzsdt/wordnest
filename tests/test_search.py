# -*- coding: utf-8 -*-
"""搜索接口回归：中文释义、义项、替换、拼写纠错、排序与鉴权。"""


def test_search_chinese_sense_hits_attain(client):
    """搜「购买」必须能找到 attain —— 这条只写在 word_senses.meaning 里"""
    j = client.get("/api/search", query_string={"q": "购买"}).get_json()
    assert j["ok"] is True and j["total"] > 0
    hits = {it["word"]: it for it in j["items"]}
    assert "attain" in hits
    assert hits["attain"]["hit"] == "sense"
    assert "购买" in hits["attain"]["hit_text"]


def test_search_exact_word_ranks_first(client):
    j = client.get("/api/search", query_string={"q": "abandon"}).get_json()
    assert j["items"][0]["word"] == "abandon"
    assert j["items"][0]["hit"] == "word"


def test_search_synonym_meaning_has_results(client):
    """「获得」在主释义里基本没有，靠近义/替换的 syn_meaning 才搜得到"""
    j = client.get("/api/search", query_string={"q": "获得"}).get_json()
    assert j["total"] > 10
    assert any(it["hit"] in ("meaning", "sense", "synonym") for it in j["items"])


def test_search_fuzzy_typo(client):
    j = client.get("/api/search", query_string={"q": "suceptible"}).get_json()
    assert j["fuzzy"] is True
    assert any(it["word"] == "susceptible" for it in j["items"])


def test_search_no_match_is_empty(client):
    j = client.get("/api/search", query_string={"q": "xyzzyq"}).get_json()
    assert j["total"] == 0 and j["items"] == []


def test_search_requires_login(anon):
    # /api/* 未登录按接口约定回 401 JSON，不是跳登录页
    r = anon.get("/api/search?q=abandon")
    assert r.status_code == 401
    assert r.is_json and r.get_json()["ok"] is False
