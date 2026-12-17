import sqlite3, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for bak in ('words.db.before-simhidden.bak', 'words.db.before-freecollo.bak'):
    p = os.path.join(ROOT, bak)
    if not os.path.exists(p):
        continue
    a = sqlite3.connect(p)
    b = sqlite3.connect(os.path.join(ROOT, 'words.db'))
    A = {r[1]: r[0] for r in a.execute('select id, word from words')}
    B = {r[1]: r[0] for r in b.execute('select id, word from words')}
    gone = sorted(set(A) - set(B))
    print('== %s ：%d 词，现在 %d 词，少 %d ==' % (bak, len(A), len(B), len(gone)))
    print('   少掉的：', gone[:40])
    print('   新增的：', sorted(set(B) - set(A))[:20])