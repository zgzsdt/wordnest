"""给 yield 补「产量/出产」义项，并把农业词连成一片。

做三件事：
1. yield 原来只有一个义项「放弃、屈服、收益」，把「放弃」义整出来的近义（desert / discard /
   ditch / hurl）是错的——hurl 是"扔"。改成三个义项：产量（粮食）、屈服、收益，近义按义项重挂。
2. 补 8 个农业词（plow / fertilizer / irrigation / livestock / pesticide / ranch / manure /
   harvester），库里已有的 34 个农业词不动。
3. 按"收获—播种—耕作—灌溉—肥料—牲畜—牧场—土地"几条线把近义连起来，读一篇农业文章时
   顺着图就能把一片词带出来。

用法：
    .venv\\Scripts\\python.exe tools\\add_agriculture.py --dry   # 只看要改什么
    .venv\\Scripts\\python.exe tools\\add_agriculture.py         # 落库（自动备份）
"""
import os
import shutil
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "words.db")
BAK = os.path.join(BASE, "words.db.before-agri.bak")
DRY = "--dry" in sys.argv

AGRI = "农业、种植与畜牧"

# 补进来的词：(单词, 音标, 中文释义, freq)
ADD_WORDS = [
    ("plow", "/plaʊ/", "犁；耕地", 240),
    ("fertilizer", "/ˈfɜːtəlaɪzə(r)/", "肥料", 260),
    ("irrigation", "/ˌɪrɪˈɡeɪʃn/", "灌溉", 280),
    ("livestock", "/ˈlaɪvstɒk/", "家畜；牲畜", 300),
    ("pesticide", "/ˈpestɪsaɪd/", "杀虫剂；农药", 320),
    ("ranch", "/rɑːntʃ/", "大牧场", 340),
    ("manure", "/məˈnjʊə(r)/", "粪肥", 380),
    ("harvester", "/ˈhɑːvɪstə(r)/", "收割机", 400),
]

# 近义关系：(源词, sense_no, 源词该义释义, 近义词, 近义词释义)
SYN_LINKS = [
    # 产量 / 收获
    ("yield", 1, "产量；出产（粮食）", "harvest", "收获"),
    ("yield", 1, "产量；出产（粮食）", "crop", "作物、收成"),
    ("yield", 1, "产量；出产（粮食）", "output", "产量、输出"),
    ("harvest", 1, "收获", "reap", "收获、获得"),
    ("harvest", 1, "收获", "crop", "作物、收成"),
    ("harvest", 1, "收获", "yield", "产量；出产"),
    ("crop", 1, "作物、收成", "grain", "谷物"),
    ("crop", 1, "作物、收成", "harvest", "收获"),
    ("reap", 1, "收获、获得", "harvest", "收获"),
    ("grain", 1, "谷物", "wheat", "小麦"),
    ("grain", 1, "谷物", "corn", "玉米"),
    ("wheat", 1, "小麦", "grain", "谷物"),
    ("corn", 1, "玉米", "grain", "谷物"),
    ("harvester", 1, "收割机", "harvest", "收获"),
    # 屈服 / 收益
    ("yield", 2, "屈服；让步", "surrender", "投降"),
    ("yield", 2, "屈服；让步", "submit", "顺从、递交"),
    ("yield", 3, "收益；利润", "profit", "利润"),
    # 播种
    ("sow", 1, "播种、母猪", "seed", "种子"),
    ("seed", 1, "种子、播种", "sow", "播种"),
    # 耕作
    ("cultivate", 1, "耕作、培养", "plough", "犁"),
    ("plough", 1, "犁", "cultivate", "耕作、培养"),
    ("plough", 1, "犁", "plow", "犁；耕地"),
    ("plow", 1, "犁；耕地", "plough", "犁"),
    ("plow", 1, "犁；耕地", "cultivate", "耕作"),
    ("cultivate", 1, "耕作、培养", "farm", "农场"),
    # 灌溉 / 肥料
    ("irrigate", 1, "灌溉", "irrigation", "灌溉"),
    ("irrigation", 1, "灌溉", "irrigate", "灌溉"),
    ("irrigate", 1, "灌溉", "water", "水"),
    ("fertiliser", 1, "化肥", "fertilizer", "肥料"),
    ("fertilizer", 1, "肥料", "fertiliser", "化肥"),
    ("fertilizer", 1, "肥料", "manure", "粪肥"),
    ("manure", 1, "粪肥", "fertilizer", "肥料"),
    # 牲畜
    ("cattle", 1, "牛", "livestock", "家畜"),
    ("cattle", 1, "牛", "herd", "群"),
    ("livestock", 1, "家畜；牲畜", "cattle", "牛"),
    ("livestock", 1, "家畜；牲畜", "herd", "群"),
    ("livestock", 1, "家畜；牲畜", "poultry", "家禽"),
    ("herd", 1, "群", "cattle", "牛"),
    ("dairy", 1, "乳制品", "cattle", "牛"),
    # 牧场
    ("pasture", 1, "牧场", "ranch", "大牧场"),
    ("pasture", 1, "牧场", "graze", "放牧"),
    ("ranch", 1, "大牧场", "pasture", "牧场"),
    ("ranch", 1, "大牧场", "livestock", "家畜"),
    ("graze", 1, "放牧", "pasture", "牧场"),
    ("graze", 1, "放牧", "feed", "喂食"),
    # 园地 / 土地
    ("orchard", 1, "果园", "plantation", "种植园"),
    ("plantation", 1, "种植园", "orchard", "果园"),
    ("plantation", 1, "种植园", "farm", "农场"),
    ("soil", 1, "泥土、国土", "field", "田地"),
    ("field", 1, "田地、场地、领域", "soil", "泥土"),
]

# 形近组：读音接近、又含农业核心词
NEW_GROUP = ("-ow 同韵 · 读音形近", ["sow", "low", "bow", "row"])


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    q = conn.execute

    def word_id(w):
        r = q("SELECT id FROM words WHERE lower(word)=?", (w,)).fetchone()
        return r["id"] if r else None

    def sense_id(wid, no):
        """按「单词 id + 第几个义项」取义项 id，挂近义必须落到具体义项上"""
        r = q("SELECT id FROM word_senses WHERE word_id=? AND sense_no=?", (wid, no)).fetchone()
        return r["id"] if r else None

    print("=== 1. 修 yield ===")
    yid = word_id("yield")
    print("  yield id =", yid)
    old = [dict(r) for r in q("SELECT * FROM word_senses WHERE word_id=? ORDER BY sense_no", (yid,))]
    print("  现有义项:", [(s["sense_no"], s["meaning"]) for s in old])
    bad = q("SELECT syn_word FROM word_synonyms WHERE word_id=?", (yid,)).fetchall()
    print("  现有近义:", [r["syn_word"] for r in bad])

    if not DRY:
        # 义项①改成"产量"，再把屈服、收益拆出来
        q("UPDATE words SET meaning=?, pos=? WHERE id=?", ("产量；出产；屈服", AGRI, yid))
        if old:
            q("UPDATE word_senses SET sense_no=1, pos=?, meaning=?, example=?, example_zh=? WHERE id=?",
              (AGRI, "产量；出产（粮食）",
               "The field yields two crops of rice a year.",
               "这块田一年产两季稻子。", old[0]["id"]))
        else:
            q("INSERT INTO word_senses(word_id,sense_no,pos,meaning,example,example_zh) VALUES(?,?,?,?,?,?)",
              (yid, 1, AGRI, "产量；出产（粮食）",
               "The field yields two crops of rice a year.", "这块田一年产两季稻子。"))
        for no, pos, mean, ex, exz in [
            (2, "领导、权力与服从", "屈服；让步",
             "The government refused to yield to pressure.", "政府拒绝向压力屈服。"),
            (3, "金钱、银行与金融", "收益；利润",
             "The investment yielded a good return.", "这笔投资带来了不错的收益。"),
        ]:
            if not q("SELECT 1 FROM word_senses WHERE word_id=? AND sense_no=?", (yid, no)).fetchone():
                q("INSERT INTO word_senses(word_id,sense_no,pos,meaning,example,example_zh) VALUES(?,?,?,?,?,?)",
                  (yid, no, pos, mean, ex, exz))
        # 错连的"抛弃"义近义全删（desert/discard/ditch/hurl）
        n = q("DELETE FROM word_synonyms WHERE word_id=? AND syn_word IN ('desert','discard','ditch','hurl')",
              (yid,)).rowcount
        print("  删掉错连近义:", n, "条")

    print("\n=== 2. 补农业词 ===")
    added = 0
    for w, ph, mean, fr in ADD_WORDS:
        has = word_id(w)
        if has:
            print("  已存在:", w, has)
            continue
        print("  新增:", w, mean)
        if DRY:
            continue
        cur = q("INSERT INTO words(word,phonetic,pos,meaning,freq,level,source) VALUES(?,?,?,?,?,?,?)",
                (w, ph, AGRI, mean, fr, "考研", "manual-agri"))
        nid = cur.lastrowid
        q("INSERT INTO word_senses(word_id,sense_no,pos,meaning) VALUES(?,?,?,?)", (nid, 1, AGRI, mean))
        added += 1
    print("  共新增", added, "个")

    print("\n=== 3. 连近义 ===")
    made = skip = miss = orphan = 0
    for src, no, src_mean, syn, syn_mean in SYN_LINKS:
        sid_word = word_id(src)
        side_syn = word_id(syn)
        sid = sense_id(sid_word, no) if sid_word else None
        if not sid_word or not side_syn:
            print("  跳过（缺词）:", src, "->", syn,
                  "" if sid_word else f"[{src} 不在库]", "" if side_syn else f"[{syn} 不在库]")
            miss += 1
            continue
        if sid is None:
            print("  注意（无该义项，挂到词上）:", src, "第", no, "义 ->", syn)
            orphan += 1
        if q("SELECT 1 FROM word_synonyms WHERE word_id=? AND lower(syn_word)=?", (sid_word, syn.lower())).fetchone():
            skip += 1
            continue
        if DRY:
            print("  将连:", src, "->", syn)
            made += 1
            continue
        q("INSERT INTO word_synonyms(word_id,sense_id,meaning,syn_word,syn_meaning) VALUES(?,?,?,?,?)",
          (sid_word, sid, src_mean, syn, syn_mean))
        made += 1
    print(f"  新连 {made} 条，已存在 {skip} 条，缺词 {miss} 条，未落到义项 {orphan} 条")

    print("\n=== 4. 形近组 ===")
    reason, members = NEW_GROUP
    have = q("SELECT id FROM similar_groups WHERE reason=?", (reason,)).fetchone()
    if have:
        print("  组已存在:", have["id"])
    else:
        print("  新建组:", reason, members)
        if not DRY:
            gid = q("INSERT INTO similar_groups(reason) VALUES(?)", (reason,)).lastrowid
            for i, m in enumerate(members, 1):
                r = q("SELECT id,phonetic,pos,meaning FROM words WHERE lower(word)=?", (m,)).fetchone()
                q("INSERT INTO similar_words(group_id,word_id,word,phonetic,pos,meaning,ord) VALUES(?,?,?,?,?,?,?)",
                  (gid, r["id"] if r else None, m, (r["phonetic"] if r else ""),
                   (r["pos"] if r else ""), (r["meaning"] if r else ""), i))

    if not DRY:
        conn.commit()
        print("\n已提交。")
    else:
        print("\n--dry：未写库。")
    conn.close()


if __name__ == "__main__":
    if not DRY and not os.path.exists(BAK):
        shutil.copy2(DB, BAK)
        print("已备份 ->", os.path.basename(BAK))
    main()