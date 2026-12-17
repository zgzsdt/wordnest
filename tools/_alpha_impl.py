import sqlite3
import time

c = sqlite3.connect("words.db")

print("=== words 表上的索引 ===")
for name, sql in c.execute(
    "select name, sql from sqlite_master where type='index' and tbl_name='words'"
):
    print(f"{name}: {sql}")

print("\n=== 执行计划：按字母序（项目实际用法）===")
for r in c.execute(
    "explain query plan select id,word from words order by word collate nocase limit 20 offset 0"
):
    print("   ", tuple(r))

print("\n=== 执行计划：不加 NOCASE（纯 BINARY）===")
for r in c.execute(
    "explain query plan select id,word from words order by word limit 20 offset 0"
):
    print("   ", tuple(r))

print("\n=== 实测耗时（取前 20 条）===")
t = time.perf_counter()
for _ in range(20):
    c.execute(
        "select id,word from words order by word collate nocase limit 20 offset 0"
    ).fetchall()
print("   NOCASE 排序 20 次平均", round((time.perf_counter() - t) / 20 * 1000, 2), "ms")

t = time.perf_counter()
for _ in range(20):
    c.execute("select id,word from words order by word limit 20 offset 0").fetchall()
print("   BINARY 排序 20 次平均", round((time.perf_counter() - t) / 20 * 1000, 2), "ms")

print("\n=== 深分页对比 ===")
for off in (0, 3000, 6000):
    t = time.perf_counter()
    c.execute(
        "select id,word from words order by word collate nocase limit 20 offset ?", (off,)
    ).fetchall()
    print(f"   OFFSET {off:<5}", round((time.perf_counter() - t) * 1000, 2), "ms")
c.close()