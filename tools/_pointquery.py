import sqlite3
import time

c = sqlite3.connect("words.db")

plan_a = "explain query plan select id from words where word='have' collate nocase"
plan_b = "explain query plan select id from words where word='Have'"  # 大写，BINARY 下不等
print("NOCASE 查询计划:", [tuple(r)[3] for r in c.execute(plan_a)])
print("BINARY 查询计划:", [tuple(r)[3] for r in c.execute(plan_b)])

n = 3000
t = time.perf_counter()
for _ in range(n):
    c.execute("select id from words where word=? collate nocase", ("have",)).fetchall()
d1 = (time.perf_counter() - t) / n * 1000
print(f"\nNOCASE 点查 平均 {d1*1000:.1f} 微秒")

t = time.perf_counter()
for _ in range(n):
    c.execute("select id from words where word=?", ("have",)).fetchall()
d2 = (time.perf_counter() - t) / n * 1000
print(f"BINARY 点查 平均 {d2*1000:.1f} 微秒")
print(f"倍数 {d2/d1:.1f}x")

print("\nBINARY 下查大写 'Have' 能不能查到：")
print("  ", c.execute("select id,word from words where word='Have'").fetchall())
print("NOCASE 下查大写 'Have'：")
print("  ", c.execute("select id,word from words where word='Have' collate nocase").fetchall())
c.close()