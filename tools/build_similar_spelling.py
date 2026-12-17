# -*- coding: utf-8 -*-
"""按「拼写高度相似」补全形近词组。

补的是三类现有资料没覆盖、但背单词时特别容易混的关系：

  ① 一个词是另一个词的子串 —— abroad 里的 road / broad
  ② 只差一个字母 —— 替换（abroad→aboard 之外，broad→bored）、增删（abroad→broad）
  ③ 字母顺序换一下（变位词）—— board 与 broad 是同一组字母换了个序

做法：先算两两「直接相似」的边，再用连通分量聚成组（和 merge_similar.py
的链式聚类同一个思路，文档作者本来也是按读音一路排下来的），最后受三道上限
约束：组内最多 8 词、一个词最多进 3 组、追加不删原有成员。

用法：
  python tools/build_similar_spelling.py --dry      # 只看会加多少，不写库
  python tools/build_similar_spelling.py            # 写库（先自动备份）
"""
import argparse
import os
import shutil
import sqlite3
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")

MAX_GROUP = 8          # 组内成员上限：图上形近束最多画这么多，再多就挤成一团
MAX_GROUPS_PER_WORD = 3
MIN_LEN = 3            # 短于 3 个字母的子串关系全是噪音（in / of / an）
MAX_LEN_DIFF = 3       # 长度差上限：只差一两个字母那几类用它
MAX_CONTAIN_DIFF = 6   # 子串关系专用上限，比它宽 —— offspring 里那一整块 off 也该看得见

# 纯功能词不拿来当种子：the ⊂ there、and ⊂ hand 这种连出来对背单词没帮助。
# off / out / over / under 不在此列：它们本身就是构词成分，offend 里的 off、
# outside 里的 out、overcome 里的 over 正是背单词时该一眼看出来的东西。
STOP = set("""a an the of to in on at by for with and or but is are was were be been
it its this that these those he she they we you i me my your his her our their not no
yes do does did have has had will would can could may might must shall should as if so
than then there here when where which who whom whose what how why all any some each
every both few many much more most other another such own same very just only also too
once up down again further just per""".split())

# 派生后缀：把短词从长词里挖掉，剩下这一坨要是后缀，说明是派生词（offer = off + er）
DERIV = set("""er ing ion ence ance ment ness ful less able ible ive ous ly al ic ity ist ism
ize ise ary ory ure ual ial ee ship hood ward wise dom ish age ate ant ent ed en th y""".split())

# 单独看不出是后缀、拆进长词里全是巧合的那几个（man+age=manage、man+ual=manual）。
# 三个字母的短词碰上它们只降到 5 分，不当「真构词」顶到最前面。
WEAK_DERIV = set("""er ed en th y age ate ant ent ual ial ee""".split())

# 这几个词在英语里不参与构词，跟谁「包含」纯属字母凑巧：
# ten ⊂ often / rotten / tenant、ice ⊂ justice / notice、car ⊂ carpet / carrot。
# 不排除的话它们的图上一片无关词。off / out / over / under / day / man / work 这些
# 反过来是构词主力，不能进这张表。
WEAK_SEED = {"car", "ear", "ten", "ice", "war", "per"}

# 全库小写词集，contain_rel 判断「挖掉短词后剩下的那块是不是个词」要用。
# 各入口调 load_words 之后再 set_word_universe() 注入，避免两条脚本各算一份。
_WORDS = set()


def set_word_universe(words):
    global _WORDS
    _WORDS = set(words)


def lev1(a, b):
    """编辑距离是否恰好为 1（增 / 删 / 换一个字母）"""
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diff = [i for i in range(la) if a[i] != b[i]]
        return len(diff) == 1
    if la > lb:
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


def swap1(a, b):
    """等长，且只差一次相邻字母交换（form ↔ from）"""
    if len(a) != len(b) or a == b:
        return False
    diff = [i for i in range(len(a)) if a[i] != b[i]]
    return (len(diff) == 2 and diff[1] - diff[0] == 1
            and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])


def anagram_close(a, b):
    """字母多重集相同（真变位），或只差一个字母（board / abroad 这种）"""
    if abs(len(a) - len(b)) > 1:
        return False
    if sorted(a) == sorted(b):
        return True
    if len(a) != len(b):
        # 长度差 1：短的每个字母都要能被长的覆盖，且只多一个字母。
        # 短词不到 4 个字母时这条件太松（one 的字母全在 nose / bone 里），不认
        if min(len(a), len(b)) < 4:
            return False
        sa, sb = sorted(a), sorted(b)
        if len(sa) > len(sb):
            sa, sb = sb, sa
        i = j = miss = 0
        while i < len(sa) and j < len(sb):
            if sa[i] == sb[j]:
                i += 1
                j += 1
            else:
                miss += 1
                j += 1
                if miss > 1:
                    return False
        return True
    return False


def substr_rel(a, b):
    """短的是长的子串（子串本身也要 ≥3 个字母）——老规则，长度差紧咬 3 个字母"""
    short, long = (a, b) if len(a) <= len(b) else (b, a)
    if len(short) < MIN_LEN or len(long) - len(short) > MAX_LEN_DIFF:
        return False
    return short in long


def contain_rel(a, b):
    """短的是长的子串时，判断这个「包含」值不值得算形近，值得就返回 5 或 6，不值得返回 0。

    字母层面凑巧的重合到处都是（friend 尾巴上的 end、separate 尾巴上的 rate），
    直接按「谁是子串」连，offend 会拉住 friend / legend，图的形近束就废了。
    区分办法是把短词从长词里挖掉，看剩下的那块是什么：

      · 剩下的是个词  —— offend = off+end、bedroom = bed+room、notebook = note+book
                       —— 真构词，长度差放宽到 6 个字母，给 6 分
      · 剩下的是派生后缀 —— offer = off+er、working = work+ing —— 同样 6 分
      · 剩下的是复数/过去式标记 s / es / d / ed —— books = book+s
      · 剩下的是「fri」「accu」「leg」这种碎块 —— 巧合，只有长度差 ≤3 才勉强认，给 5 分

    分两档是为了排序：out 的邻居里 outside / outline / outcome 必须排在
    mouth / south / youth 前面 —— 前者是真构词，后者只是碰巧夹着一个 out。
    短词夹在中间的情况（coffee 里的 off、mouth 里的 out）一律 5 分。
    """
    short, long = (a, b) if len(a) <= len(b) else (b, a)
    if len(short) < MIN_LEN or short == long or short not in long:
        return 0
    if short in WEAK_SEED:
        return 0
    diff = len(long) - len(short)
    if diff > MAX_CONTAIN_DIFF:
        return 0
    i = long.find(short)
    if i == 0:                                  # 短词在开头：offer / offend / bedroom 里的 bed
        rest = long[len(short):]
        if rest in _WORDS and len(rest) >= MIN_LEN:
            return 6
        if rest in DERIV or rest in ("s", "es", "d", "ed"):
            if len(short) == MIN_LEN and rest in WEAK_DERIV:
                return 5                        # man+age=manage、man+ual=manual：巧合，不上前排
            return 6
        if rest in STOP:                        # overall = over + all，功能词也是构词的一部分
            return 6
        return 5 if diff <= MAX_LEN_DIFF else 0
    if i + len(short) == len(long):             # 短词在结尾：bedroom 里的 room
        rest = long[:i]
        if rest in _WORDS and len(rest) >= MIN_LEN:
            return 6
        if rest in STOP:                        # today = to + day、everyday = every + day
            return 6
        if rest in DERIV and len(rest) >= 4:    # able / ment / ness / ship 这种长后缀
            return 6
        return 0                                # fri+end、accu+rate —— 不算
    return 5 if diff <= MAX_LEN_DIFF else 0     # 夹在中间：coffee 里的 off


def osa(a, b, cap=3):
    """带相邻交换的编辑距离（Damerau / OSA 变体），超过 cap 提前返回 cap+1。

    普通 Levenshtein 会把 broad→bored 算成 3（r、o 各换一次），
    但这两个词实际是「r 和 o 调了个位 + a 换成 e」，人眼看着只差一点点；
    OSA 允许一次相邻交换算一步，这样才是 2。
    """
    la, lb = len(a), len(b)
    if abs(la - lb) > cap:
        return cap + 1
    prev2 = None
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb
        best = cur[0]
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if (i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]):
                cur[j] = min(cur[j], prev2[j - 2] + 1)
            best = min(best, cur[j])
        if best > cap:
            return cap + 1
        prev2, prev = prev, cur
    return prev[lb]


def lev(a, b, cap=3):
    """编辑距离（带提前退出，超过 cap 就别算了）"""
    la, lb = len(a), len(b)
    if abs(la - lb) > cap:
        return cap + 1
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb
        best = cur[0]
        for j in range(1, lb + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] != b[j - 1]))
            best = min(best, cur[j])
        if best > cap:
            return cap + 1
        prev = cur
    return prev[lb]


VOWELS = set("aeiou")


def skeleton(w):
    """辅音骨架：abroad / broad / board / bored 都是 brd"""
    return "".join(c for c in w if c not in VOWELS)


def vowel_str(w):
    return "".join(c for c in w if c in VOWELS)


def relate(a, b):
    """返回相似度评分，0 表示不算形近。

    6 = 一个词里实实在在包着另一个，挖掉短词剩下的是词/后缀（offend 里的 off 与 end、
        bedroom 里的 room、offer 里的 off）—— 这类最该出现在图上，所以分最高
    5 = 夹在中间或剩余是碎块的子串（coffee 里的 off、mouth 里的 out）
    4 = 只差一个字母、字母完全打乱
    3 = 字母多重集只差一个（abroad 比 board 多一个 a）、辅音骨架相同（brd 家族）
    """
    if a == b:
        return 0
    if len(a) < MIN_LEN or len(b) < MIN_LEN:
        return 0
    c = contain_rel(a, b)
    if c:
        return c                       # offend → off / end、bedroom → bed / room
    if lev1(a, b) or swap1(a, b):
        return 4                       # 少一个 / 多一个 / 换一个；form ↔ from
    if anagram_close(a, b):
        return 4                       # 字母顺序打乱：board 与 broad 同字母，abroad 比 board 多一个 a
    # 辅音骨架相同 + 长度接近 + 元音也没差多少：abroad / broad / board / bored / bread 都是 brd，
    # 但 dread（drd）、spread（sprd）、unload（nld）进不来，比按编辑距离放宽干净得多
    if (len(a) >= 4 and len(b) >= 4 and abs(len(a) - len(b)) <= 2
            and skeleton(a) == skeleton(b) and osa(vowel_str(a), vowel_str(b), 2) <= 2):
        return 3
    return 0


def load_words(cur):
    rows = cur.execute("SELECT id, word FROM words").fetchall()
    out = []
    for r in rows:
        w = (r["word"] or "").strip().lower()
        if not w or not w.isalpha():     # 短语、带连字符的先不动
            continue
        if w in STOP:
            continue
        out.append((r["id"], w))
    return out


def build_edges(words):
    """按长度分桶，只跟长度差 ≤3 的比，避免 5,699² 全量"""
    by_len = defaultdict(list)
    for wid, w in words:
        by_len[len(w)].append((wid, w))
    edges = defaultdict(dict)             # wid -> {wid: score}
    lens = sorted(by_len)
    for L in lens:
        for d in range(0, MAX_LEN_DIFF + 1):
            M = L + d
            if M not in by_len:
                continue
            left, right = by_len[L], by_len[M]
            same = (d == 0)
            for i, (id1, w1) in enumerate(left):
                start = i + 1 if same else 0
                for j in range(start, len(right)):
                    id2, w2 = right[j]
                    s = relate(w1, w2)
                    if s:
                        edges[id1][id2] = s
                        edges[id2][id1] = s
    return edges


def components(edges, word_of):
    """把相似的词聚成组。

    不能用「整张图取连通分量」：ation / tion / ing 这类后缀会把成百个词串成
    一个大分量，一个组塞不下就只剩前 8 个、其余词在自己的图上再也看不到形近。
    所以改成覆盖式贪心：先往已有的形近组里补空位，剩下的按「连得最多」当种子
    现开一组，每个词只落进一个组，图上最多 8 个形近，不会挤成一团。
    """
    groups = []            # [[wid, ...], ...]
    placed = {}            # wid -> 组下标

    order = sorted(edges, key=lambda x: (-len(edges[x]), len(word_of[x]), word_of[x]))
    for seed in order:
        if seed in placed:
            continue
        mates = [n for n in sorted(edges[seed],
                                   key=lambda n: (-edges[seed][n], abs(len(word_of[n]) - len(word_of[seed])), word_of[n]))
                 if n not in placed]
        batch = [seed] + mates[:MAX_GROUP - 1]
        if len(batch) < 2:
            continue
        gi = len(groups)
        groups.append(batch)
        for w in batch:
            placed[w] = gi
    return groups


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--write", action="store_true",
                    help="确实要往 similar_words 里写组时才加（会新增上千组，一般不需要）")
    args = ap.parse_args()

    if not args.dry and not args.write:
        print("这个脚本现在的定位是「规则库 + 干跑」：relate / substr_rel / osa 等函数被")
        print("tools/build_spelling_index.py 复用，生成 data/spelling_neighbors.json，")
        print("/api/word 读它往形近里补 —— 数据库里的 similar_words 不动。")
        print("要看会补成什么样：加 --dry。真要写进 similar_words：再加 --write。")
        return 0

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    words = load_words(cur)
    word_of = {wid: w for wid, w in words}
    set_word_universe(word_of.values())     # contain_rel 判「剩下的块是不是词」要用
    print(f"候选词 {len(words)} 个（跳过短语与功能词）")

    edges = build_edges(words)
    n_edge = sum(len(v) for v in edges.values()) // 2
    print(f"直接相似边 {n_edge} 条，涉及 {len(edges)} 个词")

    # 现有组：组 -> 成员（按 ord），词 -> 所在组
    group_members = defaultdict(list)
    for r in cur.execute("SELECT group_id, word_id, word FROM similar_words ORDER BY group_id, ord"):
        if r["word_id"] and r["word_id"] in word_of:
            group_members[r["group_id"]].append(r["word_id"])
    word_groups = defaultdict(set)
    for gid, ms in group_members.items():
        for wid in ms:
            word_groups[wid].add(gid)

    plan_add = []      # (group_id, [wid...]) 追加进现有组
    plan_new = []      # [ [wid...] ] 新建组
    placed = set()     # 已经落进新组的词

    # 只按「种子的直接相似词」成组，不做链式传递：链下去会把 road → load → loaf
    # 这种一路滚进来，abroad 的图上就混满 load / loaf / adverb。
    # 一个词只要在某个新组里出现过，就不再当别的组的种子，组数才不会失控。
    # 旧组原样保留（那是人工/资料来的，不删），新组跟它取并集后由接口去重。
    for seed in sorted(edges, key=lambda x: (-len(edges[x]), len(word_of[x]), word_of[x])):
        if seed in placed:
            continue
        mates = [n for n in sorted(edges[seed],
                                   key=lambda n: (-edges[seed][n],
                                                  abs(len(word_of[n]) - len(word_of[seed])),
                                                  word_of[n]))
                 if len(word_groups[n]) < 3]
        pool = [seed] + mates[:MAX_GROUP - 1]
        if len(pool) < 2:
            continue
        plan_new.append(pool)
        placed.update(pool)
        for n in pool:
            word_groups[n].add(-len(plan_new))   # 负数当临时组号，写库时换成真实 id

    n_add_members = sum(len(m) for m in plan_add) + sum(len(m) for m in plan_new)
    print(f"计划：新建 {len(plan_new)} 组、往 {len(plan_add)} 个现有组追加 {n_add_members} 个成员")

    # 抽查几个词
    def show(w):
        hit = [m for m in plan_new if w.lower() in [word_of[x] for x in m]]
        hit2 = [(g, m) for g, m in plan_add if w.lower() in [word_of[x] for x in m]]
        if hit:
            print(f"  {w} -> 新组 " + " / ".join(word_of[x] for x in hit[0]))
        if hit2:
            print(f"  {w} -> 并入组 {hit2[0][0]} " + " / ".join(word_of[x] for x in hit2[0][1]))
        if not hit and not hit2:
            print(f"  {w} -> 无变化")
    for w in ("abroad", "board", "broad", "bored", "road", "form", "from", "school", "quiet", "quite"):
        show(w)

    if args.dry:
        print("dry-run，未写库")
        return

    bak = DB + ".before-spelling.bak"
    if not os.path.exists(bak):
        shutil.copyfile(DB, bak)
        print(f"已备份 {os.path.basename(bak)}")

    reason = "形近补全 · 拼写相似"
    for members in plan_new:
        cur.execute("INSERT INTO similar_groups(reason) VALUES (?)", (reason,))
        gid = cur.lastrowid
        for o, wid in enumerate(members):
            w = word_of[wid]
            cur.execute("""INSERT INTO similar_words(group_id, word_id, word, ord)
                           VALUES (?,?,?,?)""", (gid, wid, w, o))
    for gid, members in plan_add:
        base = group_size.get(gid, 0)
        for o, wid in enumerate(members):
            cur.execute("""INSERT INTO similar_words(group_id, word_id, word, ord)
                           VALUES (?,?,?,?)""", (gid, wid, word_of[wid], base + o))
    con.commit()
    print("--- 落库后")
    print("组数", cur.execute("SELECT COUNT(*) FROM similar_groups").fetchone()[0])
    print("成员", cur.execute("SELECT COUNT(*) FROM similar_words").fetchone()[0])
    print("word_id 空值", cur.execute("SELECT COUNT(*) FROM similar_words WHERE word_id IS NULL").fetchone()[0])
    bad = cur.execute("SELECT COUNT(*) FROM similar_words sw LEFT JOIN similar_groups g ON g.id=sw.group_id WHERE g.id IS NULL").fetchone()[0]
    print("孤儿成员", bad)
    print("外键检查", "OK" if not cur.execute("PRAGMA foreign_key_check").fetchall() else "有错")
    con.close()


if __name__ == "__main__":
    sys.exit(main())