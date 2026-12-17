# -*- coding: utf-8 -*-
"""按手写笔记把 develop / cultivate / raise / promote 四个词关联起来。

手写笔记（图）：develop / cultivate / raise / promote —— 「培养、促进、提高」一组同义。

它们的现有义项各管一摊（develop 发展、cultivate 耕作培养、raise 举起、
promote 促进），所以不能硬塞进某一个义项，处理办法：
  · develop / cultivate / promote 挂在各自已有的那个义项下；
  · raise 是「举起；提出」，跟「培养」不是一回事，新增义项 2「提高；培养」再挂。
每个词都拿到另外三个，四个词的词群图各自都能看全这一族。

另外删掉 develop 身上一条错边：`making`（名词，syn_meaning 是一整串名词释义，
明显是自动匹配时把名词条塞错了），它不是 develop 的近义词。

幂等：已存在的边跳过，可重复跑。
用法：.venv\\Scripts\\python.exe tools\\add_develop_family.py
"""
import os
import sqlite3

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "words.db")

# (词, 该义项中文, 近义词, 近义词中文, kind, 挂到哪个义项)
EDGES = [
    # develop 发展
    ("develop", "发展", "cultivate", "培养；耕作", "synonym", "发展"),
    ("develop", "发展", "promote", "促进；提升", "synonym", "发展"),
    ("develop", "发展", "raise", "提高；培养", "synonym", "发展"),
    # cultivate 耕作、培养
    ("cultivate", "耕作、培养", "develop", "发展", "synonym", "耕作、培养"),
    ("cultivate", "耕作、培养", "promote", "促进；提升", "synonym", "耕作、培养"),
    ("cultivate", "耕作、培养", "raise", "提高；培养", "synonym", "耕作、培养"),
    # promote 促进
    ("promote", "促进", "develop", "发展", "synonym", "促进"),
    ("promote", "促进", "cultivate", "培养；耕作", "synonym", "促进"),
    ("promote", "促进", "raise", "提高；培养", "synonym", "促进"),
    # raise 提高；培养（新义项）
    ("raise", "提高；培养", "develop", "发展", "synonym", "提高；培养"),
    ("raise", "提高；培养", "cultivate", "培养；耕作", "synonym", "提高；培养"),
    ("raise", "提高；培养", "promote", "促进", "synonym", "提高；培养"),
]

# raise 新增的义项：词, 义项中文, 词性/题材
NEW_SENSES = [
    ("raise", "提高；培养", "变化、发展与趋势"),
]

# 要清掉的错边：(词, 近义词)。正反两个方向都清，否则图上还会以「反向近义」的粉色节点冒出来。
BAD_EDGES = [
    ("develop", "making"),
    ("making", "develop"),
]


def word_id(cur, word):
    r = cur.execute("SELECT id FROM words WHERE word=? COLLATE NOCASE", (word,)).fetchone()
    if not r:
        raise SystemExit(f"词库里没有 {word}")
    return r["id"]


def sense_id(cur, wid, meaning):
    r = cur.execute("SELECT id FROM word_senses WHERE word_id=? AND meaning=?", (wid, meaning)).fetchone()
    if not r:
        raise SystemExit(f"找不到义项：word_id={wid} meaning={meaning}")
    return r["id"]


def main():
    conn = sqlite3.connect(DB, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    cur = conn.cursor()

    # 1) 补义项
    for word, meaning, pos in NEW_SENSES:
        wid = word_id(cur, word)
        if cur.execute("SELECT id FROM word_senses WHERE word_id=? AND meaning=?", (wid, meaning)).fetchone():
            print(f"  义项已存在：{word} / {meaning}")
            continue
        nxt = cur.execute("SELECT COALESCE(MAX(sense_no),0)+1 FROM word_senses WHERE word_id=?", (wid,)).fetchone()[0]
        cur.execute(
            "INSERT INTO word_senses (word_id, sense_no, pos, meaning) VALUES (?,?,?,?)",
            (wid, nxt, pos, meaning),
        )
        print(f"  新义项：{word} 义项{nxt} {meaning}")

    # 2) 清错边
    for word, syn in BAD_EDGES:
        wid = word_id(cur, word)
        n = cur.execute(
            "DELETE FROM word_synonyms WHERE word_id=? AND syn_word=? COLLATE NOCASE AND kind='synonym'", (wid, syn)
        ).rowcount
        print(f"  清错边：{word} -> {syn}（{n} 条）")

    # 3) 连边
    added = skipped = 0
    for word, wmean, syn, syn_meaning, kind, sense_meaning in EDGES:
        wid = word_id(cur, word)
        sid = sense_id(cur, wid, sense_meaning)
        if cur.execute(
            "SELECT 1 FROM word_synonyms WHERE word_id=? AND syn_word=? COLLATE NOCASE AND kind=?", (wid, syn, kind)
        ).fetchone():
            skipped += 1
            continue
        cur.execute(
            "INSERT INTO word_synonyms (word_id, meaning, syn_word, syn_meaning, sense_id, kind) VALUES (?,?,?,?,?,?)",
            (wid, wmean, syn, syn_meaning, sid, kind),
        )
        added += 1
        print(f"  + {word} -> {syn}（{syn_meaning}）")

    conn.commit()

    # 汇总
    print("\n结果：")
    for word in ("develop", "cultivate", "raise", "promote"):
        wid = word_id(cur, word)
        for s in cur.execute("SELECT id, sense_no, meaning FROM word_senses WHERE word_id=? ORDER BY sense_no", (wid,)):
            syns = [r[0] for r in cur.execute(
                "SELECT syn_word FROM word_synonyms WHERE sense_id=? AND kind='synonym' ORDER BY syn_word COLLATE NOCASE", (s["id"],))]
            print(f"  {word} 义项{s['sense_no']}「{s['meaning']}」{len(syns)} 条：{', '.join(syns)}")
    print(f"\n新增边 {added} 条，已存在跳过 {skipped} 条")
    conn.close()


if __name__ == "__main__":
    main()