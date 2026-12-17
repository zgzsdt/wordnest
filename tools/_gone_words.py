import sqlite3, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bak = sqlite3.connect(os.path.join(ROOT, 'words.db.before-simhidden.bak'))
bak.row_factory = sqlite3.Row
cur = sqlite3.connect(os.path.join(ROOT, 'words.db'))

targets = ['abhorrence', 'acrobat', 'adept', 'allege', 'auction', 'brisk', 'captive',
           'cart', 'cater', 'coat', 'contagious', 'deed', 'embody', 'radioactive', 'sanction']
print('== 这些词在备份里有什么，现在还剩什么 ==')
for t in targets:
    r = bak.execute('select id, word, meaning, phonetic from words where word=? collate nocase', (t,)).fetchone()
    if not r:
        print('  %-12s 备份里也没有' % t)
        continue
    wid = r['id']
    s = bak.execute('select count(*) from word_senses where word_id=?', (wid,)).fetchone()[0]
    y = bak.execute('select count(*) from word_synonyms where word_id=?', (wid,)).fetchone()[0]
    grp = [x[0] for x in bak.execute('select distinct group_id from similar_words where word_id=?', (wid,))]
    now = cur.execute('select 1 from words where id=?', (wid,)).fetchone()
    print('  %-12s #%-5d %-12s 义项%d 近义%d 组%s ｜现在库中%s' %
          (t, wid, (r['meaning'] or '')[:12], s, y, grp, '在' if now else '已删除'))