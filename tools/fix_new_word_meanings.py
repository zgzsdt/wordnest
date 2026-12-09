# -*- coding: utf-8 -*-
"""把 add_missing_words.py 补进来的那批词的释义改回中文。

朗文返回的是英英释义，直接入库会让词群图的义项节点显示成一句长英文
（"①good at something that needs care and skill"），和词库里其它词的中文风格不一致。
这个脚本按考研常考义给出中文主义，多余义项删掉，只留 1~2 条。

用法：
    python tools/fix_new_word_meanings.py --dry
    python tools/fix_new_word_meanings.py
"""
import argparse
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# word -> 中文义项（按顺序覆盖前 N 条 sense，多余的删掉）
MEANINGS = {
    "ensue": ["随后发生、接着发生"],
    "skeptical": ["怀疑的、持怀疑态度的"],
    "afflict": ["折磨、使痛苦"],
    "intent": ["意图、目的", "专注的、坚决的"],
    "wreath": ["花圈、花环"],
    "scared": ["害怕的、恐惧的"],
    "lessen": ["减少、减轻"],
    "relatively": ["相对地、比较地"],
    "zealous": ["热心的、狂热的"],
    "weaken": ["削弱、减弱"],
    "inquire": ["询问、打听"],
    "uncertain": ["不确定的", "犹豫的、没把握的"],
    "reside": ["居住、定居", "存在于"],
    "intensify": ["加强、加剧"],
    "canon": ["教规、准则", "经典作品、正典"],
    "flutter": ["飘动、拍打翅膀", "紧张不安"],
    "adept": ["熟练的、内行的"],
}


# word -> 语义主题（沿用词库里已有的分类体系，训练场靠它挑同主题干扰项）
POS = {
    "ensue": "因果、条件与逻辑关系",
    "skeptical": "真伪、虚实与确定性",
    "afflict": "帮助、阻碍与影响",
    "intent": "目的、计划与方法",
    "wreath": "宗教、信仰与仪式",
    "scared": "情绪与情感",
    "lessen": "数量、程度与范围",
    "relatively": "副词(方式/时间/程度)",
    "zealous": "性格与品性",
    "weaken": "帮助、阻碍与影响",
    "inquire": "问答、请求、命令与建议",
    "uncertain": "真伪、虚实与确定性",
    "reside": "建筑、房屋与住所",
    "intensify": "变化、发展与趋势",
    "canon": "宗教、信仰与仪式",
    "flutter": "移动、运输与位置变化(通用动词)",
    "adept": "通用形容词(性质状态杂项)",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    db = sqlite3.connect(os.path.join(BASE, "words.db"))
    db.row_factory = sqlite3.Row
    cur = db.cursor()
    changed = 0
    removed = 0

    for word, zh in MEANINGS.items():
        row = cur.execute("SELECT id, meaning FROM words WHERE lower(word)=?", (word,)).fetchone()
        if not row:
            print(f"  {word:12s} 不在词库，跳过")
            continue
        senses = cur.execute("SELECT id, meaning FROM word_senses WHERE word_id=? ORDER BY sense_no, id",
                             (row["id"],)).fetchall()
        print(f"  {word:12s} 原 {len(senses)} 义项 -> {len(zh)} 条：{' / '.join(zh)}")
        if args.dry:
            continue
        cur.execute("UPDATE words SET meaning=?, pos=? WHERE id=?",
                    (zh[0], POS.get(word, ""), row["id"]))
        for i, text in enumerate(zh):
            if i < len(senses):
                cur.execute("UPDATE word_senses SET meaning=?, pos=? WHERE id=?",
                            (text, POS.get(word, ""), senses[i]["id"]))
            else:
                n = cur.execute("SELECT COALESCE(MAX(sense_no),0)+1 FROM word_senses WHERE word_id=?",
                                (row["id"],)).fetchone()[0]
                cur.execute("INSERT INTO word_senses(word_id, sense_no, pos, meaning) VALUES (?,?,?,?)",
                            (row["id"], n, POS.get(word, ""), text))
        for extra in senses[len(zh):]:
            cur.execute("DELETE FROM word_senses WHERE id=?", (extra["id"],))
            removed += 1
        changed += 1

    if args.dry:
        print("\ndry-run，不写库")
        return
    db.commit()
    print(f"\n改了 {changed} 个词的释义，删掉多余义项 {removed} 条")
    print("抽查：", cur.execute(
        "SELECT word, meaning FROM words WHERE lower(word) IN "
        "('adept','intent','weaken','canon','flutter')").fetchall() and
        cur.execute("SELECT word, meaning FROM words WHERE lower(word) IN "
                    "('adept','intent','weaken','canon','flutter')").fetchall())


if __name__ == "__main__":
    main()