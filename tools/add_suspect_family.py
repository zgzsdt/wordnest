"""按手写原表给 suspect 挂上同族词（spect- = 看）。

手写那张表（图片 cfb357f8）写的是：

    suspect  /səˈspekt/  v. 猜想，推测
    ≫ sus- 下面   spect- 看
    ≫ suspicious = skeptical = doubtful
    ≫ spect- 看：inspect 调查  spectator 观众  spectacles 眼镜  spectacular 壮观的
                prospect 前景，愿景  perspective 观点，视角  retrospect 回顾

库里原来 suspect 身上只有 doubt / suspicion / sceptical / skeptical 四条近义，
`spect-` 那一整族只躺在词根词缀页里，词群图上一个都看不见。这个脚本补三样：

  1. 义项「怀疑」改成「怀疑；猜想」，跟手写的「猜想，推测」对上
  2. 近义补 suspicious / doubtful（skeptical 本来就有，跳过）
  3. inspect / spectator / spectacles / spectacular / prospect / perspective /
     retrospect 以「同类词」身份进图，侧栏标「同 spect- 词根」
     —— 图例里没有「词根」节点，同类词是唯一画得出来的位置
  4. 词库缺的两个词补成词条：doubtful（怀疑的）、spectacles（眼镜），
     spectacles 同时挂上 spect 词根

幂等：词按拼写判重、义项按中文判重、近义按 (word_id, syn_word) 判重、词缀按 (词, 词缀) 判重。

用法：.venv\\Scripts\\python.exe tools\\add_suspect_family.py
"""

import os
import sqlite3

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "words.db")

# 词库里没有、但这张手写表要用到的词
# 词: (音标, 词性, 释义, 例句, 例句中文)
NEW_WORDS = {
    "doubtful": ("/ˈdaʊtfl/", "通用形容词(性质状态杂项)", "怀疑的；不确定的",
                 "It is doubtful whether the plan will work.",
                 "这个计划是否行得通还很难说。"),
    "spectacles": ("/ˈspektəklz/", "工具、器械与设备", "眼镜",
                   "He wiped his spectacles and put them on.",
                   "他擦了擦眼镜，戴上。"),
}

# 义项改名：手写写的是「猜想，推测」，原来只有「怀疑」
SENSE_RENAME = {"suspect": ("怀疑", "怀疑；猜想")}

# (词, 近义词, 近义中文, kind, 图上标签/近义所属, 挂到哪个义项)
EDGES = [
    ("suspect", "suspicious", "怀疑的；可疑的", "synonym", "怀疑；猜想", "怀疑；猜想"),
    ("suspect", "doubtful", "怀疑的；不确定的", "synonym", "怀疑；猜想", "怀疑；猜想"),
    ("suspect", "inspect", "检查；视察", "category", "同 spect- 词根", "怀疑；猜想"),
    ("suspect", "spectator", "观众", "category", "同 spect- 词根", "怀疑；猜想"),
    ("suspect", "spectacles", "眼镜", "category", "同 spect- 词根", "怀疑；猜想"),
    ("suspect", "spectacular", "壮观的；场面盛大的", "category", "同 spect- 词根", "怀疑；猜想"),
    ("suspect", "prospect", "前景；愿景", "category", "同 spect- 词根", "怀疑；猜想"),
    ("suspect", "perspective", "观点；视角", "category", "同 spect- 词根", "怀疑；猜想"),
    ("suspect", "retrospect", "回顾；回想", "category", "同 spect- 词根", "怀疑；猜想"),
]

# 补进来的词要挂的词根
AFFIX_LINKS = [("spectacles", "spect")]


def get_word(db, w):
    return db.execute("SELECT id FROM words WHERE word=?", (w,)).fetchone()


def ensure_word(db, w, info):
    r = get_word(db, w)
    if r:
        return r["id"], False
    phonetic, pos, meaning, ex, ex_zh = info
    wid = db.execute(
        "INSERT INTO words (word, phonetic, pos, meaning, example, example_zh, source, level) "
        "VALUES (?,?,?,?,?,?,'manual','考研')",
        (w, phonetic, pos, meaning, ex, ex_zh),
    ).lastrowid
    db.execute(
        "INSERT INTO word_senses (word_id, sense_no, pos, meaning, example, example_zh) "
        "VALUES (?,1,?,?,?,?)",
        (wid, pos, meaning, ex, ex_zh),
    )
    return wid, True


def sense_id(db, wid, meaning):
    r = db.execute("SELECT id FROM word_senses WHERE word_id=? AND meaning=?", (wid, meaning)).fetchone()
    return r["id"] if r else None


def main():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    added = {"word": 0, "sense": 0, "edge": 0, "affix": 0}

    for w, info in NEW_WORDS.items():
        _, created = ensure_word(db, w, info)
        added["word"] += int(created)
        added["sense"] += int(created)

    # 义项改名
    for w, (old, new) in SENSE_RENAME.items():
        wid = get_word(db, w)["id"]
        if sense_id(db, wid, old):
            db.execute("UPDATE word_senses SET meaning=? WHERE word_id=? AND meaning=?", (new, wid, old))

    for w, sw, sw_zh, kind, label, on_sense in EDGES:
        wid = get_word(db, w)["id"]
        sid = sense_id(db, wid, on_sense)
        if not sid:
            raise SystemExit(f"{w} 缺义项「{on_sense}」")
        if not get_word(db, sw):
            raise SystemExit(f"词库里没有 {sw}，先补词条")
        if db.execute("SELECT id FROM word_synonyms WHERE word_id=? AND syn_word=?", (wid, sw)).fetchone():
            continue
        db.execute(
            "INSERT INTO word_synonyms (word_id, meaning, syn_word, syn_meaning, sense_id, kind) "
            "VALUES (?,?,?,?,?,?)",
            (wid, label, sw, sw_zh, sid, kind),
        )
        added["edge"] += 1

    for w, affix in AFFIX_LINKS:
        wid = get_word(db, w)["id"]
        a = db.execute("SELECT id FROM affixes WHERE affix=?", (affix,)).fetchone()
        if not a:
            raise SystemExit(f"词缀表里没有 {affix}")
        if db.execute("SELECT id FROM word_affixes WHERE word_id=? AND affix_id=?", (wid, a["id"])).fetchone():
            continue
        db.execute(
            "INSERT INTO word_affixes (word_id, affix_id, kind, pos_in) VALUES (?,?,'root',1)",
            (wid, a["id"]),
        )
        added["affix"] += 1

    db.commit()

    wid = get_word(db, "suspect")["id"]
    print("suspect 义项：")
    for s in db.execute("SELECT id, sense_no, meaning FROM word_senses WHERE word_id=? ORDER BY sense_no", (wid,)):
        print(f"  {s['sense_no']}. {s['meaning']} (id={s['id']})")
    print("suspect 关联：")
    for s in db.execute("SELECT syn_word, syn_meaning, kind, sense_id FROM word_synonyms WHERE word_id=? ORDER BY kind, syn_word", (wid,)):
        print(f"  {s['kind']:9s} {s['syn_word']:13s} {s['syn_meaning']:14s} sense={s['sense_id']}")
    print(f"写入：新词 {added['word']}、义项 {added['sense']}、关联 {added['edge']}、词缀挂词 {added['affix']}")
    db.close()


if __name__ == "__main__":
    main()