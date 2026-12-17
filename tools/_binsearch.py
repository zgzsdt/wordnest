import sqlite3
import time

c = sqlite3.connect("words.db")
words = [w for (w,) in c.execute("select word from words order by word collate nocase")]
c.close()

target = "have"
key = [w.lower() for w in words]  # 模拟 COLLATE NOCASE


def binsearch(t):
    lo, hi = 0, len(words) - 1
    steps = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        steps += 1
        cur = key[mid]
        mark = "命中" if cur == t else ("大了，往左" if cur > t else "小了，往右")
        print(f"  第{steps:>2}步  mid={mid:<5} 看到 {words[mid]:<18} {mark}")
        if cur == t:
            return mid, steps
        if cur > t:
            hi = mid - 1
        else:
            lo = mid + 1
    return -1, steps


print(f"在 {len(words)} 个词里找 '{target}'（二分）：")
pos, steps = binsearch(target)
print(f"  → 位置 {pos}，共 {steps} 步")

first = key.index(target)
print(f"\n顺序扫描的话：要走过 {first} 个词才碰到它，{first + 1} 步")

t0 = time.perf_counter()
for _ in range(2000):
    binsearch_first = None
print(f"\n二分 {len(words)} 个词理论步数 log2({len(words)}) = {len(words).bit_length()} 步")

print("\n二分和顺序扫的差距：")
print(f"  二分 {steps} 步 vs 顺序 {first + 1} 步 → 快 {round((first + 1) / steps, 1)} 倍")