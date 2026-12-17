# -*- coding: utf-8 -*-
import os, sqlite3, datetime

TMP = os.path.join(os.environ['TEMP'], 'wn_bak_probe')
CUR = r'C:\Users\27916\Desktop\求职\第一个项目——英语单词\words.db'

targets = [
    ('12/08 备份', os.path.join(TMP, 'bak_1208.db')),
    ('12/09 刘威', os.path.join(TMP, 'bak_1209.db')),
    ('12/10 杨磊', os.path.join(TMP, 'bak_1210.db')),
    ('12/12 姚春婷', os.path.join(TMP, 'bak_1212.db')),
    ('当前项目', CUR),
]

def q(c, sql, default=None):
    try:
        return c.execute(sql).fetchone()[0]
    except Exception:
        return default

rows = []
for label, path in targets:
    if not os.path.exists(path):
        rows.append((label, '缺失', '', '', '', '', ''))
        continue
    c = sqlite3.connect('file:%s?mode=ro' % path.replace('\\', '/'), uri=True)
    tabs = [r[0] for r in c.execute("select name from sqlite_master where type='table'")]
    rows.append((
        label,
        q(c, 'select count(*) from words', '-'),
        q(c, 'select count(*) from senses', '-'),
        q(c, 'select count(*) from themes', '-'),
        q(c, 'select count(*) from reading_synonyms', '无表') if 'reading_synonyms' in tabs else '无表',
        q(c, "select count(distinct cat) from reading_synonyms", '-') if 'reading_synonyms' in tabs else '-',
        q(c, 'select count(*) from writing_sentences', '无表') if 'writing_sentences' in tabs else '无表',
    ))
    c.close()

hdr = ('来源', '词条', '义项', '话题', '阅读替换', '替换组', '作文句式')
print(' | '.join(hdr))
print('-' * 90)
for r in rows:
    print(' | '.join(str(x) for x in r))

# 当前库话题细分状态 + tone 分布
c = sqlite3.connect('file:%s?mode=ro' % CUR.replace('\\', '/'), uri=True)
print('\n[当前库] 含「·」的子话题:', c.execute("select count(*) from themes where name like '%·%'").fetchone()[0])
print('[当前库] tone 分布:', c.execute("select coalesce(tone,'(空)'), count(*) from reading_synonyms group by 1 order by 2 desc").fetchall())
c.close()
