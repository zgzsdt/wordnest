import sqlite3, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
c = sqlite3.connect(os.path.join(ROOT, 'words.db'))
print('== 现有「增加」类 ==')
for r in c.execute("select term,zh,note,tone,word_id from reading_synonyms where cat='增加' order by id"):
    print('  ', r)

print('\n== 候选词在词库 / 阅读替换里的状态 ==')
cands = ['add', 'contribute', 'expand', 'swell', 'widen', 'rise', 'increase', 'improve',
         'grow', 'surge', 'boost', 'augment', 'soar', 'mount', 'accumulate', 'multiply',
         'escalate', 'heighten', 'enlarge', 'extend', 'intensify', 'reinforce', 'promote',
         'ascend', 'climb', 'gains', 'upsurge', 'proliferate', 'inflate', 'amplify']
for w in cands:
    wid = c.execute('select id from words where word=? collate nocase', (w,)).fetchone()
    inr = c.execute('select cat,tone from reading_synonyms where term=? collate nocase', (w,)).fetchall()
    print('  %-13s 词库%-7s 阅读替换%s' % (w, wid[0] if wid else '无', inr or ''))

print('\n== 「上升 / 提升 / 飙升」这几类现在的词 ==')
for cat in ('上升', '提升', '飙升', '加速'):
    rows = [r[0] for r in c.execute('select term from reading_synonyms where cat=? order by id', (cat,))]
    print('  %-4s %s' % (cat, rows))