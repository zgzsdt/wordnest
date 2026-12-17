# -*- coding: utf-8 -*-
"""中文语义簇：把「制定 / 制订 / 拟定 / 起草 / 规定」这类同义说法编成一组。

两处共用同一套规则：
  tools/build_sense_syn.py  批量补全（离线跑一次，写库）
  app.py  /api/sense-suggest 编辑弹窗里点「匹配近义」时按释义现查

表在 data/zh_syn_clusters.json，一行一组，组内是同义的中文说法。
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
CLUSTERS_FILE = os.path.join(ROOT, "data", "zh_syn_clusters.json")

SPLIT = re.compile(r"[、，,；;/（）()\s]+")
# 括号里的限定语不参与匹配：beneficial 的「（法律）有权益的」按「有权益的」算，
# 否则它会跟一整串法律词（law / statute / decree）连上，意思完全不是一回事
BRACKET = re.compile(r"[（(][^）)]*[）)]")
MIN_CLUSTER_LEN = 2

_cache = {"raw": None, "map": None, "groups": {}}


def _load():
    if _cache["map"] is None:
        with open(CLUSTERS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        term2groups = {}
        for gi, group in enumerate(raw):
            for t in group:
                t = (t or "").strip()
                if len(t) >= MIN_CLUSTER_LEN:
                    term2groups.setdefault(t, set()).add(gi)
        _cache["raw"] = raw
        _cache["map"] = term2groups
    return _cache["raw"], _cache["map"]


def reload():
    """改了 JSON 之后不用重启服务"""
    _cache["raw"] = _cache["map"] = None
    _cache["groups"].clear()
    return _load()


def phrases(meaning):
    """把「规划、制订」切成 {'规划','制订'}；括号里的补充说明先去掉，再去掉尾部的「的」"""
    text = BRACKET.sub(" ", meaning or "")
    out = set()
    for p in SPLIT.split(text):
        p = p.strip()
        if not p:
            continue
        out.add(p)
        out.add(p.rstrip("的"))
    return {p for p in out if len(p) >= MIN_CLUSTER_LEN}


def groups(meaning):
    """这个释义落在哪些语义簇（组号集合）"""
    key = meaning or ""
    hit = _cache["groups"].get(key)
    if hit is not None:
        return hit
    _, term2groups = _load()
    gs = set()
    for p in phrases(key):
        gs |= term2groups.get(p, set())
    _cache["groups"][key] = gs
    return gs


def group_terms(gi):
    """某一组里所有的中文说法，给前端做提示用"""
    raw, _ = _load()
    return list(raw[gi]) if 0 <= gi < len(raw) else []


def is_inflection(word, vocab):
    """policies / costs / skills / getting 这种变形，原形也在库里，不当近义用"""
    wl = (word or "").lower()
    if len(wl) <= 3:
        return False
    if wl.endswith("ies") and wl[:-3] + "y" in vocab:
        return True
    if wl.endswith("es") and wl[:-2] in vocab:
        return True
    if wl.endswith("s") and wl[:-1] in vocab:
        return True
    if wl.endswith("ing") and wl[:-3] in vocab:
        return True
    if wl.endswith("ed") and wl[:-2] in vocab:
        return True
    return False