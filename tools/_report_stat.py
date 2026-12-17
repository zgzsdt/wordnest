import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for n in (1, 2, 3):
    p = os.path.join(ROOT, 'reports', 'batch_round%d.json' % n)
    d = json.load(open(p, encoding='utf-8'))
    print('== round %d：%d 词，fail %d ==' % (n, d['n'], d['fail']))
    # rows 只有通过的词，before/after 是快照
    if 'rows' not in d:
        # 脚本没存 rows，只存计数 —— 从 fail 明细只能看失败
        print('   （报告里没存逐词快照）')
        continue