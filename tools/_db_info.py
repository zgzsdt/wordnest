import sqlite3, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
c = sqlite3.connect(os.path.join(ROOT, 'words.db'))
print('索引数', c.execute("select count(*) from sqlite_master where type='index' and name not like 'sqlite_%'").fetchone()[0])
print('页大小', c.execute('pragma page_size').fetchone()[0])
print('页数', c.execute('pragma page_count').fetchone()[0])
print('journal_mode', c.execute('pragma journal_mode').fetchone()[0])
print('freelist_count', c.execute('pragma freelist_count').fetchone()[0])
print('文件字节', os.path.getsize(os.path.join(ROOT, 'words.db')))
print('sqlite 版本', sqlite3.sqlite_version)
# 一次 DELETE 的语句计划（看它走不走索引）
for q in ("DELETE FROM words WHERE id=1",):
    for r in c.execute('EXPLAIN QUERY PLAN ' + q):
        print('PLAN', r)