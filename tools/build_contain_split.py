# -*- coding: utf-8 -*-
"""把「一个词包着另一个词」的关系拆成结构式：legend = leg + end

输出 data/contain_splits.json：
  {"end": [{"w": "legend", "pre": "leg", "post": "", "pos": "end",
            "type": "compound", "pre_kind": "word", "post_kind": ""}, ...], ...}
type：
  compound   两块都是词（leg + end）
  derived    词 + 词缀（end + less / un + end）
  prefix     只有前缀块（en + dur + e 这种拆不开的走 coincidence）
  coincidence 剩下的字母块拆不开（ag + end + a）
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_similar_spelling as bs

NB = os.path.join(ROOT, "data", "spelling_neighbors.json")
OUT = os.path.join(ROOT, "data", "contain_splits.json")

neigh = json.load(open(NB, encoding="utf-8"))
words = set(neigh) | {w for v in neigh.values() for w in v}
bs.set_word_universe(words)

DERIV = bs.DERIV
WEAK = bs.WEAK_DERIV

# 前缀：in- / re- / un- 这些独立成不了词，但挖掉它们剩下的往往是真词根
# （intense = in + tense、recovery = re + cover + y、independent = in + dependent）。
# out / over / under 故意不放进来——它们本身是词，碰到它们该按「两个字拼起来」算。
PREFIX = set("""un re in im il ir dis mis non pre pro post anti auto bi co com con
counter de en ex extra fore hyper inter intra macro micro mono multi neo omni
pan poly quad semi sub super tele trans tri ultra uni up vice""".split())


def kind(chunk, short):
    """一小块是什么：后缀 / 词 / 前缀 / 空 / 拆不开

    先认后缀再看词库：-able -ant -age 这些同时也是独立单词，但放进长长的词里
    （descend + ant、favor + able）当后缀才是它在这里的身份。反过来，
    end / set / out / week 不在后缀表里，碰上它们就是两个词真的拼在一起。
    """
    if not chunk:
        return "none"
    c = chunk.lower()
    # 单字母的 -y 不当后缀：tiny = tin + y、bully = bull + y 全是字母撞上的，
    # 认了反而把「拆不开」硬说成「派生」
    if len(c) >= 2 and c in DERIV and c != short:
        return "affix"
    if c in words and c != short:
        return "word"
    if c in PREFIX and c != short:
        return "prefix"
    return "junk"


def split_one(s, w):
    """s 包在 w 里，给出所有拆法里最像构词的一种"""
    best = None
    for m in re.finditer(re.escape(s), w):
        pre, post = w[:m.start()], w[m.end():]
        if not (pre or post):
            continue                      # 两个字完全相同
        kp, ks = kind(pre, s), kind(post, s)
        # 优先级：两块都有解释 > 一块词 + 一块后缀 > 只有后缀 > 拆不开
        score = 0
        for k in (kp, ks):
            score += 3 if k == "word" else (2 if k == "affix" else (0 if k == "none" else -2))
        if best is None or score > best[1]:
            best = (pre, post, kp, ks, score)
    return best


def type_of(kp, ks, pre, post, short=""):
    """只描述「字面怎么拆」，不冒充词源。

    能拆开不等于这个词就是这么来的：manage = man + age 字形成立，词源上不是；
    agenda 拆成 ag + end + a 则是纯字母巧合。标签只给拆法，研究词源还得看词源词典。
    """
    # 出现拆不开的字母块，就当凑巧（gender 的 g + end + er、coffee 的 c + off + ee）
    if "junk" in (kp, ks):
        return "unanalyzable"
    # 短词自己就是个后缀（-able -ant -age），挑它当短词时，前面那块才是词根：
    # agreeable = agree + able 该算「词 + 后缀」，说成「两个词拼起来」就不对了
    if len(short) >= 2 and short.lower() in DERIV and kp in ("word", "none") and ks == "none":
        return "word-affix"
    # 短词本身在词库里，永远是「词」这一侧；剩下看另一块是词还是后缀
    #   两块都是词 / 一块词一块空  → 两个字拼起来（leg + end、off + end、week + end）
    if "word" in (kp, ks) or (kp == "none" and ks == "none"):
        # 短词自己有 5 个字母以上、旁边那块只剩三个字母还正好是个词：friends + hip 这种
        # 是「短词挑得太长」凑出来的假拆法，不当真。后缀不受这条管（dependent = depend + ent 是真的）
        if len(short) >= 5 and max(len(pre or ""), len(post or "")) <= 3:
            return "unanalyzable"
        return "two-words"
    # 只有后缀 / 只有前缀     → 词 + 黏着成分（end + ing、un + end、in + tense）
    if "affix" in (kp, ks) or "prefix" in (kp, ks):
        return "word-affix"
    return "unanalyzable"


out = {}
seen = set()
n_pair = 0
stat = {}
for s, lst in neigh.items():
    # 长词也收：understand + ing、dependent → independent、architect + ure 这些正是
    # 考研词表里最该看出结构的一批，不能因为短词自己有十个字母就漏掉
    if not (3 <= len(s) <= 14):
        continue
    for w in lst:
        if w == s or s not in w:
            continue
        if len(w) - len(s) > bs.MAX_CONTAIN_DIFF:
            continue
        key = (s, w)
        if key in seen:
            continue
        seen.add(key)
        r = split_one(s, w)
        if not r:
            continue
        pre, post, kp, ks, _ = r
        t = type_of(kp, ks, pre, post, s)
        stat[t] = stat.get(t, 0) + 1
        n_pair += 1
        out.setdefault(s, []).append({
            "w": w, "pre": pre, "post": post,
            "pos": "head" if not pre else ("tail" if not post else "mid"),
            "type": t, "pre_kind": kp, "post_kind": ks,
        })

json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("短词", len(out), "对", n_pair, "类型", stat)
for k in ("end", "off", "out", "age", "man"):
    if k in out:
        print(f"\n== {k}")
        for x in out[k]:
            print(f'   {x["w"]:14} {x["pre"]:>4} + {k} + {x["post"]:<4}  {x["type"]:12} '
                  f'[{x["pre_kind"]}/{x["post_kind"]}]')