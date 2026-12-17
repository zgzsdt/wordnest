# -*- coding: utf-8 -*-
"""写接口闭环：新增 → 读回 → 修改 → 删除（全部跑在副本库上，不碰生产数据）"""
HDR = {"X-Requested-With": "XMLHttpRequest"}


def test_word_lifecycle(client):
    r = client.post("/api/word", json={"word": "zquiztest", "meaning": "测试词", "level": "考研"}, headers=HDR)
    assert r.status_code == 200, r.get_json()
    wid = r.get_json()["id"]

    d = client.get("/api/word/%d" % wid).get_json()["word"]
    assert d["word"] == "zquiztest" and d["meaning"] == "测试词"

    r = client.put("/api/word/%d" % wid, json={"word": "zquiztest", "meaning": "测试词（改）"}, headers=HDR)
    assert r.status_code == 200
    assert client.get("/api/word/%d" % wid).get_json()["word"]["meaning"] == "测试词（改）"

    r = client.post("/api/word", json={"word": "zquiztest", "meaning": "重复"}, headers=HDR)
    assert r.status_code == 409                     # 重名不能被插两次

    assert client.delete("/api/word/%d" % wid, headers=HDR).status_code == 200
    assert client.get("/api/word/%d" % wid).status_code == 404


def test_book_add_remove(client):
    wid = client.get("/api/words", query_string={"size": 6}).get_json()["items"][0]["id"]
    assert client.post("/api/book", json={"word_id": wid, "action": "add"}, headers=HDR).status_code == 200
    ids = [it["id"] for it in client.get("/api/book").get_json()["items"]]
    assert wid in ids
    assert client.post("/api/book", json={"word_id": wid, "action": "remove"}, headers=HDR).status_code == 200
    ids = [it["id"] for it in client.get("/api/book").get_json()["items"]]
    assert wid not in ids


def test_writing_add_delete(client):
    payload = {"cat": "开篇", "phrase": "ztest phrase for ci", "meaning": "测试"}
    r = client.post("/api/writing", json=payload, headers=HDR)
    assert r.status_code == 200
    pid = r.get_json()["id"]
    items = [it for cat in client.get("/api/writing").get_json()["cats"] for it in cat["items"]]
    assert any(it["phrase"] == payload["phrase"] for it in items)
    assert client.delete("/api/writing/%d" % pid, headers=HDR).status_code == 200


def test_reading_syn_add_delete(client):
    r = client.post("/api/reading-syn", json={"cat": "测试类", "term": "ztestterm", "zh": "测试", "tone": "中"}, headers=HDR)
    assert r.status_code == 200
    pid = r.get_json()["id"]
    assert client.delete("/api/reading-syn/%d" % pid, headers=HDR).status_code == 200


def test_theme_create_delete(client):
    r = client.post("/api/themes", json={"name": "ztest主题", "desc": "测试"}, headers=HDR)
    assert r.status_code == 200
    assert any(t["name"] == "ztest主题" for t in client.get("/api/themes").get_json()["themes"])
    assert client.delete("/api/theme/ztest%E4%B8%BB%E9%A2%98", headers=HDR).status_code == 200


def test_synonym_add_then_delete(client):
    import os, sqlite3
    sid = client.get("/api/search", query_string={"q": "attain"}).get_json()["items"][0]["id"]
    sense_id = client.get("/api/word/%d" % sid).get_json()["word"]["senses"][0]["id"]
    r = client.post("/api/synonym", json={"sense_id": sense_id, "syn_word": "ztest-syn",
                                          "syn_meaning": "测试近义", "kind": "synonym"}, headers=HDR)
    assert r.status_code == 200
    syn_id = r.get_json()["id"]

    # 词库里没有 ztest-syn，详情页会按设计过滤掉它（图上也只画有词条的词），
    # 所以直接查副本库确认这一行真的落库了。
    conn = sqlite3.connect(os.environ["WORDS_DB"])
    assert conn.execute("SELECT 1 FROM word_synonyms WHERE id=? AND syn_word='ztest-syn'",
                        (syn_id,)).fetchone()
    conn.close()

    assert client.delete("/api/synonym/%d" % syn_id, headers=HDR).status_code == 200
    conn = sqlite3.connect(os.environ["WORDS_DB"])
    assert not conn.execute("SELECT 1 FROM word_synonyms WHERE id=?", (syn_id,)).fetchone()
    conn.close()


def test_study_and_quiz_log_write(client):
    wid = client.get("/api/words", query_string={"size": 6}).get_json()["items"][0]["id"]
    r = client.post("/api/study/log", json={"word_id": wid, "result": "known"}, headers=HDR)
    assert r.status_code == 200 and r.get_json()["ok"] is True
    assert "stats" in r.get_json()
    r = client.post("/api/quiz/log", json={"word_id": wid, "correct": True}, headers=HDR)
    assert r.status_code == 200 and r.get_json()["ok"] is True
