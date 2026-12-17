import sqlite3, os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
c = sqlite3.connect(os.path.join(ROOT, 'words.db'))
c.row_factory = sqlite3.Row
print('== 这次保存留下的黑名单 ==')
for r in c.execute("select * from similar_hidden where word_id in (5829,2895)"):
    print('  ', dict(r))
print('  全表行数', c.execute('select count(*) from similar_hidden').fetchone()[0])
print('  actress 现在形近（组内）', c.execute('select count(*) from similar_words where word_id=5829').fetchone()[0])

# 影响面：没有人工组、只有拼写邻居的词有多少（这些词以前全删形近都会「删不掉」）
np = json.load(open(os.path.join(ROOT, 'data/spelling_neighbors.json'), encoding='utf-8'))
in_group = {r[0] for r in c.execute('select distinct lower(word) from similar_words')}
only_nb = [w for w, v in np.items() if v and w.lower() not in in_group]
print('\n== 影响面 ==')
print('  拼写邻居里有邻居、但不在任何人工组的词：', len(only_nb))
print('  举例：', only_nb[:12])