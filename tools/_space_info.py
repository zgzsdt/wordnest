import os
import sqlite3

p = "words.db"
c = sqlite3.connect(p)
q = lambda s: c.execute(s).fetchone()[0]

page_size = q("pragma page_size")
page_count = q("pragma page_count")
free = q("pragma freelist_count")
print("文件大小    ", round(os.path.getsize(p) / 1024 / 1024, 2), "MB")
print("页大小      ", page_size, "字节")
print("总页数      ", page_count, "→", round(page_count * page_size / 1024 / 1024, 2), "MB")
print("空闲页数    ", free, "→", round(free * page_size / 1024, 1), "KB")
print("已用页占比  ", round((page_count - free) / page_count * 100, 1), "%")
print("words 行数  ", q("select count(*) from words"))
print("缓存上限    ", q("pragma cache_size"), "(负数=KB，即", round(abs(q("pragma cache_size")) / 1024, 0), "MB)")
print("journal     ", q("pragma journal_mode"))
c.close()