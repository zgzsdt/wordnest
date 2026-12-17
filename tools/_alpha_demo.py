import sqlite3

c = sqlite3.connect(":memory:")
c.execute("CREATE TABLE t(w TEXT)")
words = [
    "apple", "Apple", "apricot", "ant", "Ant", "banana", "Banana",
    "car", "cart", "car2", "10", "9", "Zebra", "zoo", "a-bomb",
]
c.executemany("INSERT INTO t VALUES(?)", [(w,) for w in words])

print("默认 BINARY（按码点逐字节比）：")
for (w,) in c.execute("select w from t order by w"):
    print("   ", w)

print("\nCOLLATE NOCASE（忽略大小写）：")
for (w,) in c.execute("select w from t order by w collate nocase"):
    print("   ", w)

print("\n字符编码：")
for ch in "AZaz09-":
    print(f"   {ch!r} = {ord(ch)}")

print("\n逐字符比较 apple vs apricot：")
a, b = "apple", "apricot"
for i, (x, y) in enumerate(zip(a, b)):
    print(f"   第{i+1}位 {x}({ord(x)}) vs {y}({ord(y)})", "← 分出胜负" if x != y else "相同，继续")
    if x != y:
        break

print("\n你库里的真实相邻词：")
d = sqlite3.connect("words.db")
for (w,) in d.execute("select word from words where word like 'hav%' order by word collate nocase limit 6"):
    print("   ", w)
d.close()