import sqlite3, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
a = sqlite3.connect(os.path.join(ROOT, 'words.db.before-simhide2.bak'))
b = sqlite3.connect(os.path.join(ROOT, 'words.db'))
A = {r[0]: r[1] for r in a.execute('select id, word from words')}
B = {r[0]: r[1] for r in b.execute('select id, word from words')}
print('备份词条', len(A), '当前词条', len(B))
gone = [(k, A[k]) for k in A if k not in B]
new = [(k, B[k]) for k in B if k not in A]
print('备份有、现在没有的：', len(gone))
for x in gone:
    print('   #%s %s' % x)
print('现在有、备份没有的：', len(new))
for x in new:
    print('   #%s %s' % x)