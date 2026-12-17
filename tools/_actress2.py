import sqlite3, os
p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'words.db')
c = sqlite3.connect(p)
c.row_factory = sqlite3.Row

print('== 4338 是什么词 ==')
r = c.execute('select id,word,meaning,created_at,source from words where id=4338').fetchone()
print('  ', dict(r) if r else '不存在')

print('\n== actor 1585 现在的形近组 ==')
for s in c.execute('select * from similar_words where word_id=1585 order by ord'):
    print('  ', dict(s))

print('\n== 4338 现在的形近组 ==')
for s in c.execute('select * from similar_words where word_id=4338 order by ord'):
    print('  ', dict(s))

print('\n== actor 的义项 ==')
for s in c.execute('select * from word_senses where word_id=1585'):
    print('  ', dict(s))

print('\n== 近义里挂 actress 的那条，所属单词 ==')
print(c.execute("select w.id,w.word,w.created_at from words w where w.id=1585").fetchone()[:])

print('\n== actress 和 actor 是否同一形近组（按 group_id 反查）==')
for s in c.execute("select distinct word_id, group_id from similar_words where word_id in (5829,1585,4338)"):
    print('  ', dict(s))

print('\n== 12-09 17:40 之后新增的词（看是不是那批手工补的）==')
for s in c.execute("select id,word,created_at,source from words where created_at>='2026-12-09 17:40' order by id"):
    print('  ', dict(s))