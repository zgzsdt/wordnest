import sqlite3

PS = 4096
c = sqlite3.connect("words.db")
root_word = c.execute("select rootpage from sqlite_master where name='words'").fetchone()[0]
root_ux = c.execute("select rootpage from sqlite_master where name='ux_words_word'").fetchone()[0]
c.close()

f = open("words.db", "rb")


def page(pno):
    f.seek((pno - 1) * PS)
    return f.read(PS)


def walk(root):
    stats = {"internal": 0, "leaf": 0, "leaf_cells": 0, "int_cells": 0,
             "bytes": 0, "maxdepth": 0}
    stack = [(root, 1)]
    seen = set()
    while stack:
        pno, d = stack.pop()
        if pno in seen or pno == 0:
            continue
        seen.add(pno)
        p = page(pno)
        t = p[0]
        n = int.from_bytes(p[3:5], "big")
        stats["bytes"] += PS
        stats["maxdepth"] = max(stats["maxdepth"], d)
        if t in (2, 5):
            stats["internal"] += 1
            stats["int_cells"] += n
            if d > 12:
                continue
            for i in range(n):
                off = int.from_bytes(p[12 + i * 2: 14 + i * 2], "big")
                child = int.from_bytes(p[off:off + 4], "big")
                stack.append((child, d + 1))
            stack.append((int.from_bytes(p[8:12], "big"), d + 1))
        else:
            stats["leaf"] += 1
            stats["leaf_cells"] += n
    return stats


for label, root, expect in (("words 表", root_word, 6888), ("ux_words_word 索引", root_ux, 6888)):
    s = walk(root)
    print(f"\n=== {label}（根页 {root}）===")
    print("  内部页（只放导航指针）", s["internal"], "个，共", s["int_cells"], "个分隔 key")
    print("  叶子页（真正存数据）  ", s["leaf"], "个")
    print("  叶子页里的记录数      ", s["leaf_cells"], "（期望", expect, "）")
    print("  占用                  ", round(s["bytes"] / 1024 / 1024, 2), "MB")
    print("  树深                  ", s["maxdepth"], "层")
    if s["leaf"]:
        print("  叶子页平均装          ", round(s["leaf_cells"] / s["leaf"], 1), "条/页")

f.close()