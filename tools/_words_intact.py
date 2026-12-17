import sqlite3, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
c = sqlite3.connect(os.path.join(ROOT, 'words.db'))
c.row_factory = sqlite3.Row

for wid, name in ((2895, 'assert'), (5829, 'actress')):
    w = c.execute('select * from words where id=?', (wid,)).fetchone()
    print('== %s (#%d) ==' % (name, wid))
    if not w:
        print('   词条不见了！')
        continue
    print('   词条在：', w['word'], '/', w['phonetic'], '/', w['meaning'])
    print('   义项', c.execute('select count(*) from word_senses where word_id=?', (wid,)).fetchone()[0],
          '｜近义', c.execute('select count(*) from word_synonyms where word_id=?', (wid,)).fetchone()[0],
          '｜搭配', c.execute('select count(*) from word_collocations where word_id=?', (wid,)).fetchone()[0])
    print('   形近组内行', c.execute("select count(*) from similar_words where word_id=? and lower(word)<>?",
                                (wid, name)).fetchone()[0],
          '｜黑名单', [r[0] for r in c.execute('select word from similar_hidden where word_id=?', (wid,))])

print('\n== 两个词现在还能被搜到吗 ==')
for q in ('assert', 'actress'):
    r = c.execute("select id,word from words where word=? collate nocase", (q,)).fetchall()
    print('  ', q, '→', [dict(x) for x in r])

print('\n== 全库词条数（对照：修复前也是 6907）==')
print('  ', c.execute('select count(*) from words').fetchone()[0])