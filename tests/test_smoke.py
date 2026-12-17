# -*- coding: utf-8 -*-
"""只读接口全量冒烟：41 个 /api 里的 21 个 GET 都必须 200 + ok:true。
（/api/audio 与 /api/def 会访问外网词典，单独在 test_security 里测非法参数）"""
import urllib.parse


def test_every_read_endpoint_alive(client):
    j = client.get("/api/words", query_string={"size": 6}).get_json()
    wid = j["items"][0]["id"]
    detail = client.get("/api/word/%d" % wid).get_json()["word"]
    sid = detail["senses"][0]["id"]
    theme = client.get("/api/themes").get_json()["themes"][0]["name"]
    aid = client.get("/api/affixes").get_json()["affixes"][0]["id"]

    paths = [
        "/api/health",
        "/api/overview",
        "/api/letters",
        "/api/words?page=1&size=6",
        "/api/search?q=abandon",
        "/api/word/%d" % wid,
        "/api/themes",
        "/api/theme/" + urllib.parse.quote(theme),
        "/api/sense/%d" % sid,
        "/api/affixes",
        "/api/affix/%d" % aid,
        "/api/writing",
        "/api/reading-syn",
        "/api/sense-suggest?meaning=" + urllib.parse.quote("放弃") + "&wid=%d" % wid,
        "/api/similar?word=attain",
        "/api/similar_groups?letter=a",
        "/api/contain?q=able",
        "/api/graph",
        "/api/book",
        "/api/study",
        "/api/quiz?n=3",
    ]
    failed = []
    for p in paths:
        r = client.get(p)
        body = r.get_json(silent=True) or {}
        if r.status_code != 200 or body.get("ok") is not True:
            failed.append((p, r.status_code, body.get("msg")))
    assert not failed, failed
    assert len(paths) == 21
