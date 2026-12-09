# -*- coding: utf-8 -*-
"""解析两份形近词资料 -> similar_data.json
- 完整版124组表格：词可带※/★标记或编号前缀，列数3/4/5混排，逐行容错解析
- 考研第一部分：只取"单词+中文"的干净行，作为平铺词条（不编组，避免错误配对）
"""
import json, re
from docx import Document

WORD = re.compile(r'^[A-Za-z][A-Za-z \-]*$')
POS = re.compile(r'^[a-z]+\.')
CLEAN = re.compile(r'^([A-Za-z][A-Za-z\-]+)\s*[,，]?\s*([\u4e00-\u9fff].{1,80})$')


def parse_row(cells):
    """从一行的所有非空单元格里解析 (word, phon, pos, mean)；无词返回 None"""
    texts = [c for c in cells if c]
    word = None
    idx = -1
    for i, c in enumerate(texts):
        s = c
        if s.startswith('※') or s.startswith('★'):
            s = s[1:].strip()
        s = re.sub(r'^\d+\.\s*', '', s).strip()
        if WORD.match(s):
            word = s
            idx = i
            break
    if word is None:
        return None
    rest = texts[idx + 1:]
    phon = pos = mean = ''
    if rest and rest[0].startswith('['):
        phon = rest[0]
        rest = rest[1:]
    if rest and rest[0].startswith('#'):   # 原表 #N/A 缺失数据
        return word, '', '', ''
    if rest:
        if POS.match(rest[0]):
            pos = rest[0]
            mean = ' '.join(rest[1:]).strip()
        else:
            mean = ' '.join(rest).strip()
    return word, phon, pos, mean


groups = []
# ---- 完整版 ----
f2 = r'C:\Users\27916\Desktop\考研\英语\英语资料\大学英语四六级大纲词汇形近易混词（完整版）.docx'
doc = Document(f2)
for t in doc.tables:
    words = []
    for r in t.rows:
        cells = [c.text.strip() for c in r.cells]
        parsed = parse_row(cells)
        if parsed:
            w, phon, pos, mean = parsed
            words.append({"w": w, "phon": phon, "pos": pos, "mean": mean})
        elif words:
            extra = ' '.join(c for c in cells if c).strip()
            if extra and words[-1]["mean"] != extra:
                words[-1]["mean"] = (words[-1]["mean"] + ' ' + extra).strip()
    if len(words) >= 2:
        groups.append(words)
print('完整版解析出 %d 组' % len(groups))

# ---- 完整版的段落区词条（※/★ 开头、tab分列、释义可跨行） ----
def parse_para_entry(text):
    t = text
    if t.startswith('※') or t.startswith('★'):
        t = t[1:].strip()
    elif not WORD.match(t.split('\t')[0]):
        return None
    parts = t.split('\t')
    w = parts[0].strip()
    if not WORD.match(w):
        return None
    phon = pos = mean = ''
    i = 1
    if i < len(parts) and parts[i].strip().startswith('['):
        phon = parts[i].strip()
        i += 1
    rest = ' '.join(p.strip() for p in parts[i:]).strip()
    if rest:
        if POS.match(rest):
            pos = rest.split(' ', 1)[0]
            mean = rest[len(pos):].strip()
        else:
            mean = rest
    return {"w": w, "phon": phon, "pos": pos, "mean": mean}


para_entries = []      # 段落区解析出的词条（原始顺序）
for p in doc.paragraphs:
    t = p.text.strip()
    if not t or t.startswith('大学英语四六级'):
        continue
    if t.startswith('※') or t.startswith('★'):
        e = parse_para_entry(t)
        if e:
            para_entries.append(e)
    elif para_entries:  # 释义续行
        para_entries[-1]["mean"] = (para_entries[-1]["mean"] + ' ' + t).strip()
print('段落区解析出词条 %d 条' % len(para_entries))

known = set()
for g in groups:
    for w in g:
        known.add(w["w"].lower())
extra = []
for e in para_entries:
    if e["w"].lower() not in known:
        extra.append({"w": e["w"], "mean": e["mean"]})
        known.add(e["w"].lower())
print('段落区去重后并入补充 %d 条' % len(extra))

# ---- 考研第一部分：干净行做平铺词条 ----
f1 = r'C:\Users\27916\Desktop\考研\英语\英语资料\考研形近词整理第一部分(1).docx'
doc1 = Document(f1)
for p in doc1.paragraphs:
    t = p.text.strip()
    m = CLEAN.match(t)
    if m and m.group(1).lower() not in known:
        extra.append({"w": m.group(1), "mean": m.group(2)})
        known.add(m.group(1).lower())
print('考研补充词条（全量去重后）共 %d 条' % len(extra))

out = r'C:\Users\27916\Desktop\求职\第一个项目——英语单词\similar_data.json'
data = {"groups": groups, "extra": extra}
with open(out, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
n_words = sum(len(g) for g in groups)
print('已写出', out, '| 形近词组 %d 组 / %d 词，考研补充 %d 条' % (len(groups), n_words, len(extra)))
