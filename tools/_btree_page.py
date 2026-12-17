import sqlite3

TYPES = {2: "内部索引页", 5: "内部表页", 10: "叶子索引页", 13: "叶子表页"}
PS = 4096

c = sqlite3.connect("words.db")
root = c.execute("select rootpage from sqlite_master where name='words'").fetchone()[0]
ux = c.execute("select rootpage from sqlite_master where name='ux_words_word'").fetchone()[0]
print("words 表根页号      ", root)
print("ux_words_word 根页号", ux)

f = open("words.db", "rb")


def show(pno, label):
    f.seek((pno - 1) * PS)
    p = f.read(PS)
    t = p[0]
    n = int.from_bytes(p[3:5], "big")
    print(f"\n[{label}] 第 {pno} 页  文件偏移 {(pno-1)*PS:,}")
    print("  页头前 16 字节:", p[:16].hex(" "))
    print("  页类型        ", t, TYPES.get(t, "?"))
    print("  cell 数量     ", n)
    if t in (2, 5):
        right = int.from_bytes(p[8:12], "big")
        print("  最右子页号    ", right)
        ptrs = [int.from_bytes(p[12 + i * 2: 14 + i * 2], "big") for i in range(min(n, 5))]
        print("  前几个 cell 指针（页内偏移）", ptrs)
        for off in ptrs[:3]:
            child = int.from_bytes(p[off:off + 4], "big")
            klen = int.from_bytes(p[off + 4:off + 8], "big")
            print(f"    cell@{off}: 子页号={child}  key长度={klen}")
    return t


# 表根页可能是内部页，逐层往下
show(root, "words 表根")
show(ux, "唯一索引根")

# 找到 words 的一个叶子页
def first_leaf(pno):
    for _ in range(20):
        f.seek((pno - 1) * PS)
        p = f.read(PS)
        t = p[0]
        if t not in (2, 5):
            return pno, p
        n = int.from_bytes(p[3:5], "big")
        if n == 0:
            return pno, p
        off = int.from_bytes(p[12:14], "big")
        pno = int.from_bytes(p[off:off + 4], "big")
    return pno, p

leaf, page = first_leaf(root)
print(f"\n[沿第一个子页一路向下] 到达叶子页 {leaf}，类型 {TYPES.get(page[0])}，cell 数 {int.from_bytes(page[3:5],'big')}")

f.close()
c.close()