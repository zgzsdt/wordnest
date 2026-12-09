# -*- coding: utf-8 -*-
"""朗文在线词典（LDOCE）「同义组」解析模块。

在 ldoce.py 的英英释义之外，额外解析词条页里的两块数据：

1. class="SYN"       —— 义项级「SYN 同义词」，一个义项通常给一个同义词
2. class="ThesBox"   —— 词条级 THESAURUS 板块，按 Section 分组，
                        每组若干 Exponent（同义说法），带英文释义与语域标签

返回结构与 ldoce.parse_page 兼容（senses 仍是 pos/def 列表），
新增 groups / syn 两个字段，供 tools/build_synonyms_ldoce.py 写库使用。
"""
import hashlib
import os
import re

from ldoce import clean, fetch_page

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_ldoce_cache")

SENSE_OPEN = re.compile(r'<span class="Sense" id="[^"]*__(\d+)"')
BOX_OPEN = re.compile(r'<span class="ThesBox"')
EXP_OPEN = re.compile(r'<span class="Exponent"')
SEC_OPEN = re.compile(r'<span class="Section"')


def _cache_path(word):
    h = hashlib.md5(word.encode("utf-8")).hexdigest()[:10]
    safe = re.sub(r"[^a-z0-9\-]+", "_", word.lower())[:40]
    return os.path.join(CACHE_DIR, f"{safe}.{h}.html")


def fetch_cached(word, timeout=20, use_cache=True):
    """带本地缓存地抓词页：命中缓存直接读盘，未命中才发请求"""
    p = _cache_path(word)
    if use_cache and os.path.exists(p) and os.path.getsize(p) > 5000:
        with open(p, "r", encoding="utf-8") as f:
            return f.read()
    html_text = fetch_page(word, timeout=timeout)
    if html_text and len(html_text) > 5000:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(html_text)
    return html_text


def _sense_blocks(entry):
    """把词条切成义项块：[(序号, 起始偏移, 块内 HTML)]"""
    marks = [(int(m.group(1)), m.start()) for m in SENSE_OPEN.finditer(entry)]
    blocks = []
    for i, (no, start) in enumerate(marks):
        end = marks[i + 1][1] if i + 1 < len(marks) else len(entry)
        blocks.append((no, start, entry[start:end]))
    return blocks


def _parse_boxes(entry, sense_marks):
    """解析词条内所有 ThesBox：返回 [{sense_no, title, members:[...]}]"""
    boxes = []
    starts = [m.start() for m in BOX_OPEN.finditer(entry)]
    for i, start in enumerate(starts):
        # 块边界：下一个 ThesBox / 下一个义项起点 / 词条末尾
        ends = [s for s in starts[i + 1:]] + [s for s, _ in sense_marks if s > start] + [len(entry)]
        end = min(ends)
        block = entry[start:end]
        # 该 box 归属哪个义项：取它之前最近的义项序号，没有则为 0（词条级）
        before = [no for no, s in sense_marks if s < start]
        sense_no = before[-1] if before else 0
        # 按 Section 切分，保留每个组的标题与成员
        secs = [m.start() for m in SEC_OPEN.finditer(block)]
        if not secs:
            secs = [0]
        for j, sec_start in enumerate(secs):
            sec_end = secs[j + 1] if j + 1 < len(secs) else len(block)
            sec = block[sec_start:sec_end]
            m_title = re.search(r'class="SectionTitle">(.*?)</span>', sec, re.S)
            title = clean(m_title.group(1)) if m_title else ""
            members = []
            for ex in EXP_OPEN.split(sec)[1:]:
                m_exp = re.search(r'class="display EXP">(.*?)</span>', ex, re.S)
                if not m_exp:
                    continue
                # 标签之间原本没有空格（in bad condition 会粘成 inbad condition），先补空格再洗
                raw = m_exp.group(1).replace("</span>", "</span> ").replace("</a>", "</a> ")
                exp = clean(raw)
                if not exp:
                    continue
                m_def = re.search(r'class="DEF">(.*?)</span>', ex, re.S)
                m_reg = re.search(r'class="REGISTERLAB">(.*?)</span>', ex, re.S)
                members.append({
                    "exp": exp,
                    "def": clean(m_def.group(1)) if m_def else "",
                    "reg": clean(m_reg.group(1)) if m_reg else "",
                })
            if members:
                boxes.append({"sense_no": sense_no, "title": title, "members": members})
    return boxes


def parse_thes(html_text):
    """解析整页：{"senses":[{no,pos,def}], "groups":[{sense_no,title,members}], "syn":{no: 词}}"""
    out = {"senses": [], "groups": [], "syn": {}}
    if not html_text:
        return out
    for entry in re.split(r'(?=<span class="ldoceEntry Entry")', html_text)[1:]:
        m_pos = re.search(r'class="POS">(.*?)</span>', entry, re.S)
        pos = clean(m_pos.group(1)) if m_pos else ""
        marks = [(int(m.group(1)), m.start()) for m in SENSE_OPEN.finditer(entry)]
        for no, _, block in _sense_blocks(entry):
            m_def = re.search(r'class="DEF">(.*?)</span>', block, re.S)
            out["senses"].append({"no": no, "pos": pos,
                                  "def": clean(m_def.group(1)) if m_def else ""})
            m_syn = re.search(
                r'class="SYN">\s*<span class="synopp span">SYN</span>(.*?)</span>', block, re.S)
            if m_syn:
                s = clean(m_syn.group(1)).strip(" /")
                if s and len(s) < 60:
                    out["syn"][no] = s
        out["groups"].extend(_parse_boxes(entry, marks))
    return out


def lookup(word, timeout=20, use_cache=True):
    """查一个词的义项 + 同义组：抓取失败返回 None"""
    html_text = fetch_cached(word, timeout=timeout, use_cache=use_cache)
    if not html_text:
        return None
    parsed = parse_thes(html_text)
    if not parsed["senses"] and not parsed["groups"]:
        return None
    return parsed