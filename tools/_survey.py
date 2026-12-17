# 一次性盘点：库里的表、行数、以及几项「该有数据却没数据」的检查
import sqlite3, os
c = sqlite3.connect(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'words.db'))
tabs = [r[0] for r in c.execute("select name from sqlite_master where type='table' order by name")]
print('== 表与行数 ==')
for t in tabs:
    try:
        n = c.execute('select count(*) from "%s"' % t).fetchone()[0]
    except Exception:
        n = '?'
    print('%-26s %s' % (t, n))

def one(sql, *a):
    try:
        return c.execute(sql, a).fetchone()[0]
    except Exception as e:
        return 'ERR:' + str(e)

print('\n== 关键完整性 ==')
checks = [
 ('词条总数', "select count(*) from words"),
 ('有音标', "select count(*) from words where phonetic is not null and trim(phonetic)<>''"),
 ('空等级', "select count(*) from words where level is null or trim(level)=''"),
 ('有多义项的词', "select count(distinct word_id) from word_senses"),
 ('无义项的词', "select count(*) from words w where not exists(select 1 from word_senses s where s.word_id=w.id)"),
 ('有形近的词', "select count(distinct a.word_id) from similar_words a"),
 ('有近义的词', "select count(distinct word_id) from word_synonyms"),
 ('有搭配的词', "select count(distinct word_id) from word_collocations"),
 ('有话题的词', "select count(distinct word_id) from word_themes"),
 ('孤立词(无义项无近义无形近)', "select count(*) from words w where not exists(select 1 from word_senses s where s.word_id=w.id) and not exists(select 1 from similar_words a where a.word_id=w.id) and not exists(select 1 from word_synonyms y where y.word_id=w.id)"),
 ('similar_hidden 行数', "select count(*) from similar_hidden"),
]
for name, sql in checks:
    print('%-28s %s' % (name, one(sql)))