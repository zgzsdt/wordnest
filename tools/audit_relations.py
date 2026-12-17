# -*- coding: utf-8 -*-
"""全库自查：找「写进去了但页面上看不见 / 只连了一边」的关系。

只读，不改库。输出 7 类问题：
  A 义项为空的词（图上有词没有义项环）
  B 近义/搭配的 sense_id 为空（孤儿行，只在编辑弹窗里存在）
  C 近义只连了一边（对面在库、但对面没有反向行）
  D 近义指向的词不在 words 表里（死链）
  E 义项释义为空 / 纯英文没译中文
  F 词没有音标（发音仍可点，但显示是空的）
  G 近义 kind 不在 synonym/category/replace 之内
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")


def main():
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    con.row_factory = sqlite3.Row
    q = lambda s, p=(): con.execute(s, p).fetchall()

    print("=== 规模 ===")
    for t in ("words", "word_senses", "word_synonyms", "word_collocations",
              "similar_words", "reading_synonyms"):
        print("  %-18s %d" % (t, q("SELECT COUNT(*) FROM %s" % t)[0][0]))

    A = q("SELECT w.id,w.word FROM words w WHERE NOT EXISTS "
          "(SELECT 1 FROM word_senses s WHERE s.word_id=w.id) ORDER BY w.word")
    print("\nA 无义项的词: %d" % len(A))
    for r in A[:25]:
        print("   %s (%d)" % (r["word"], r["id"]))

    Bsel = ("SELECT * FROM ("
            "SELECT 'syn' k, COUNT(*) n FROM word_synonyms WHERE sense_id IS NULL "
            "UNION ALL SELECT 'col', COUNT(*) FROM word_collocations WHERE sense_id IS NULL)")
    print("\nB sense_id 为空的孤儿行:", {r["k"]: r["n"] for r in q(Bsel)})

    rows = q("SELECT s.id,s.word_id,s.sense_id,s.syn_word,s.kind,w.word src "
             "FROM word_synonyms s JOIN words w ON w.id=s.word_id")
    have = set()
    for r in rows:
        have.add((r["src"].lower(), (r["syn_word"] or "").lower(), r["kind"] or "synonym"))
    oneway = []
    for r in rows:
        b = (r["syn_word"] or "").strip().lower()
        if not b:
            continue
        if (b, r["src"].lower(), r["kind"] or "synonym") in have:
            continue
        if q("SELECT 1 FROM words WHERE lower(word)=?", (b,)):
            oneway.append((r["src"], r["syn_word"], r["kind"]))
    print("\nC 只连一边（对面在库）: %d 条" % len(oneway))
    for a, b, k in oneway[:20]:
        print("   %s -> %s  [%s]" % (a, b, k))

    dead = [r for r in rows if not q("SELECT 1 FROM words WHERE lower(word)=?",
                                     ((r["syn_word"] or "").strip().lower(),))]
    print("\nD 死链（对面不在词库）: %d 条" % len(dead))
    seen = {}
    for r in dead:
        seen[(r["syn_word"] or "").strip().lower()] = seen.get((r["syn_word"] or "").strip().lower(), 0) + 1
    for k, v in sorted(seen.items(), key=lambda x: -x[1])[:20]:
        print("   %-22s 被 %d 处引用" % (k, v))

    E = q("SELECT id,word_id,meaning FROM word_senses WHERE TRIM(COALESCE(meaning,''))=''")
    E2 = q("SELECT id,word_id,meaning FROM word_senses WHERE meaning NOT GLOB '*[一-龥]*'")
    print("\nE 义项释义为空: %d ；没有一个汉字的: %d" % (len(E), len(E2)))
    for r in E2[:12]:
        print("   sense %d: %s" % (r["id"], (r["meaning"] or "")[:60]))

    F = q("SELECT id,word FROM words WHERE TRIM(COALESCE(phonetic,''))=''")
    print("\nF 没有音标的词: %d" % len(F))
    print("   " + ", ".join(r["word"] for r in F[:40]))

    G = q("SELECT kind,COUNT(*) n FROM word_synonyms GROUP BY kind")
    print("\nG kind 分布:", {r["kind"]: r["n"] for r in G})
    return 0


if __name__ == "__main__":
    sys.exit(main())