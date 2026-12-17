import sqlite3, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
c = sqlite3.connect(os.path.join(ROOT, 'words.db'))
cands = ['increase', 'enlarge', 'extend', 'accumulate', 'multiply', 'strengthen',
         'intensify', 'heighten', 'reinforce', 'amplify', 'aggravate', 'compound',
         'expand', 'swell', 'widen', 'augment', 'grow', 'add', 'boost', 'contribute',
         'climb', 'ascend', 'mount', 'hike', 'elevate', 'surge', 'soar', 'rocket',
         'enhance', 'promote', 'improve', 'upgrade', 'lift', 'advance', 'raise']
for w in cands:
    wid = c.execute('select id from words where word=? collate nocase', (w,)).fetchone()
    zh = c.execute('select meaning from words where word=? collate nocase', (w,)).fetchone()
    inr = c.execute('select cat,tone from reading_synonyms where term=? collate nocase', (w,)).fetchall()
    print('%-12s %-7s %-26s %s' % (w, wid[0] if wid else '缺', (zh[0] if zh else '')[:26], inr or ''))