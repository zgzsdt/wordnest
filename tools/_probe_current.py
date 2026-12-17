# -*- coding: utf-8 -*-
import sqlite3, os
DB = r'C:\Users\27916\Desktop\求职\第一个项目——英语单词\words.db'
c = sqlite3.connect('file:%s?mode=ro' % DB.replace('\\','/'), uri=True)
tabs = [r[0] for r in c.execute("select name from sqlite_master where type='table' order by name")]
print('表数量:', len(tabs))
print('表名:', ', '.join(tabs))
print()
for t in tabs:
    try:
        n = c.execute('select count(*) from "%s"' % t).fetchone()[0]
        if n: print('%-28s %8d' % (t, n))
    except Exception as e:
        print(t, 'ERR', e)
print()
print('话题数:', c.execute('select count(*) from themes').fetchone()[0])
print('二级话题:', c.execute("select count(*) from themes where name like '%·%'").fetchone()[0])
print('已挂话题词次:', c.execute('select count(*) from words where theme is not null and theme<>""').fetchone()[0])
print('阅读替换 tone:', c.execute("select coalesce(nullif(tone,''),'(未定)') t, count(*) from reading_synonyms group by 1 order by 2 desc").fetchall())
c.close()
