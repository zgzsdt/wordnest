import sqlite3, os
p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'words.db')
c = sqlite3.connect(p)

print('== 孤儿 rows（word_id 在 words 里不存在）==')
for t in ('word_senses', 'word_synonyms', 'similar_words', 'word_collocations', 'word_defs', 'word_affixes'):
    n = c.execute('select count(*) from "%s" where word_id not in (select id from words)' % t).fetchone()[0]
    print('%-18s %s' % (t, n))
    if n and n < 20:
        for r in c.execute('select * from "%s" where word_id not in (select id from words) limit 6' % t):
            print('   ', r)

print('\n== similar_words.word 指向不存在的单词名 ==')
n = c.execute("select count(*) from similar_words where lower(word) not in (select lower(word) from words)").fetchone()[0]
print('条数', n)
for r in c.execute("select word_id, word from similar_words where lower(word) not in (select lower(word) from words) limit 15"):
    print('   ', r)

print('\n== 重复词名（大小写不敏感）==')
for r in c.execute("select lower(word) w, count(*), group_concat(id) from words group by w having count(*)>1 limit 15"):
    print('   ', r)

print('\n== 话题分布 ==')
for r in c.execute("select coalesce(nullif(trim(theme),''),'(空)') t, count(*) from words group by t order by 2 desc limit 14"):
    print('   ', r)

print('\n== 等级分布 ==')
for r in c.execute("select coalesce(nullif(trim(level),''),'(空)') t, count(*) from words group by t order by 2 desc limit 10"):
    print('   ', r)