"""按手写原表把 suspend 的词群图补齐。

手写那张表（图片 1b6090b9）三栏写的是：

    suspend  挂--悬挂--搁置
    ≫ sus- 下面 = sub | sustain 支撑、忍受、忍耐 / suspect 怀疑
    暂停，中止 --- 延期，延缓 = defer = postpone = delay

而库里 suspend 只有一个义项「暂停」、一条近义 pause，图上除了这两个点就只剩
「＋ 补关系」的空节点。这个脚本补五样：

  1. 第二个义项「悬挂；吊」——词根 pend 本来就是「悬挂」，原来只留了「暂停」
  2. 「暂停」义项下补 defer / postpone / delay（手写的「延期，延缓」那一串）
  3. 「悬挂」义项下补 hang
  4. 新建前缀 sus-（= sub，在下，次），挂到 suspend / sustain / suspect 三个词
  5. sustain、suspect 以「同类词」挂进 suspend 的图——图例里没有「词根」这种节点，
     同类词是唯一画得出来的位置（雾蓝点，带「类」角标）

幂等：义项按 meaning 判重、近义按 (word_id, syn_word) 判重、词缀按 affix 判重，
重复跑不会写第二条。

用法：.venv\\Scripts\\python.exe tools\\add_suspend_family.py
"""

import os
import sqlite3

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "words.db")

# 词 -> (义项序号, 词性, 义项中文, 例句, 例句翻译)
SENSES = {
    "suspend": (2, "移动、运输与位置变化(通用动词)", "悬挂；吊",
                "A lamp was suspended from the ceiling.",
                "天花板上吊着一盏灯。"),
}

# (词, 义项中文或 None, 近义词, 近义中文, 挂在哪个义项, kind)
EDGES = [
    ("suspend", "暂停", "defer", "推迟；延缓", "暂停", "synonym"),
    ("suspend", "暂停", "postpone", "推迟；延缓", "暂停", "synonym"),
    ("suspend", "暂停", "delay", "推迟；延缓", "暂停", "synonym"),
    ("suspend", "悬挂；吊", "hang", "悬挂；吊", "悬挂；吊", "synonym"),
    # 词根同族：图上没有「词根」节点，走同类词（雾蓝）
    ("suspend", "同 sus- 前缀", "sustain", "支撑；忍受", "悬挂；吊", "category"),
    ("suspend", "同 sus- 前缀", "suspect", "怀疑；嫌疑", "悬挂；吊", "category"),
]

# 前缀 sus- = sub（在下，次），手写原话「sus- 下面 = sub」
AFFIX = ("prefix", "sus", "在下，次（sub 的变体）")
AFFIX_WORDS = ["suspend", "sustain", "suspect"]


def word_id(db, w):
    r = db.execute("SELECT id FROM words WHERE word=?", (w,)).fetchone()
    if not r:
        raise SystemExit(f"词库里没有 {w}")
    return r["id"]


def sense_id(db, wid, meaning):
    r = db.execute("SELECT id FROM word_senses WHERE word_id=? AND meaning=?", (wid, meaning)).fetchone()
    return r["id"] if r else None


def main():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    added = {"sense": 0, "edge": 0, "affix": 0, "affix_word": 0}

    for w, (no, pos, meaning, ex, ex_zh) in SENSES.items():
        wid = word_id(db, w)
        if sense_id(db, wid, meaning):
            continue
        db.execute(
            "INSERT INTO word_senses (word_id, sense_no, pos, meaning, example, example_zh) "
            "VALUES (?,?,?,?,?,?)",
            (wid, no, pos, meaning, ex, ex_zh),
        )
        added["sense"] += 1

    for w, m, sw, sw_zh, on_sense, kind in EDGES:
        wid = word_id(db, w)
        sid = sense_id(db, wid, on_sense)
        if not sid:
            raise SystemExit(f"{w} 缺义项「{on_sense}」")
        if db.execute("SELECT id FROM word_synonyms WHERE word_id=? AND syn_word=?", (wid, sw)).fetchone():
            continue
        db.execute(
            "INSERT INTO word_synonyms (word_id, meaning, syn_word, syn_meaning, sense_id, kind) "
            "VALUES (?,?,?,?,?,?)",
            (wid, m, sw, sw_zh, sid, kind),
        )
        added["edge"] += 1

    kind, affix, meaning = AFFIX
    r = db.execute("SELECT id FROM affixes WHERE affix=? AND kind=?", (affix, kind)).fetchone()
    if r:
        aid = r["id"]
    else:
        aid = db.execute(
            "INSERT INTO affixes (kind, affix, meaning) VALUES (?,?,?)", (kind, affix, meaning)
        ).lastrowid
        added["affix"] += 1

    for i, w in enumerate(AFFIX_WORDS, start=1):
        wid = word_id(db, w)
        if db.execute("SELECT id FROM word_affixes WHERE word_id=? AND affix_id=?", (wid, aid)).fetchone():
            continue
        db.execute(
            "INSERT INTO word_affixes (word_id, affix_id, kind, pos_in) VALUES (?,?,?,?)",
            (wid, aid, kind, i),
        )
        added["affix_word"] += 1

    db.commit()

    # 复核
    wid = word_id(db, "suspend")
    print("suspend 义项：")
    for s in db.execute("SELECT id, sense_no, meaning FROM word_senses WHERE word_id=? ORDER BY sense_no", (wid,)):
        print(f"  {s['sense_no']}. {s['meaning']} (id={s['id']})")
    print("suspend 关联：")
    for s in db.execute("SELECT syn_word, syn_meaning, kind, sense_id FROM word_synonyms WHERE word_id=? ORDER BY kind, syn_word", (wid,)):
        print(f"  {s['kind']:9s} {s['syn_word']:10s} {s['syn_meaning']:12s} sense={s['sense_id']}")
    print("sus- 词缀例词：", [r["word"] for r in db.execute(
        "SELECT w.word FROM word_affixes wa JOIN words w ON w.id=wa.word_id "
        "JOIN affixes a ON a.id=wa.affix_id WHERE a.affix='sus' ORDER BY wa.pos_in")])
    print(f"写入：义项 {added['sense']}、近义 {added['edge']}、词缀 {added['affix']}、词缀挂词 {added['affix_word']}")
    db.close()


if __name__ == "__main__":
    main()