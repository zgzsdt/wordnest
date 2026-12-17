# 查 actress 这一个词身上到底发生过什么：主表、义项、近义、形近、话题覆盖、学习/测验/单词本记录
import sqlite3, os
p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'words.db')
c = sqlite3.connect(p)
c.row_factory = sqlite3.Row

r = c.execute("select * from words where lower(word)='actress'").fetchone()
if not r:
    print('库里没有 actress')
    raise SystemExit
w = dict(r)
print('== words 主表 ==')
for k, v in w.items():
    print('  %-12s %r' % (k, v))

wid = w['id']
print('\n== 义项 word_senses ==')
for s in c.execute('select * from word_senses where word_id=? order by sense_no', (wid,)):
    print('  ', dict(s))

print('\n== 近义 word_synonyms（本词出发）==')
for s in c.execute('select * from word_synonyms where word_id=? order by sense_id', (wid,)):
    print('  ', dict(s))

print('\n== 近义（别人挂到 actress 的）==')
for s in c.execute("select * from word_synonyms where lower(syn_word)='actress' limit 20"):
    print('  ', dict(s))

print('\n== 形近 similar_words（本词所在组）==')
for s in c.execute('select * from similar_words where word_id=? order by ord', (wid,)):
    print('  ', dict(s))
print('  -- 以 actress 名义出现在别的行的 --')
for s in c.execute("select * from similar_words where lower(word)='actress' and word_id<>?", (wid,)):
    print('  ', dict(s))

print('\n== similar_hidden ==')
for s in c.execute('select * from similar_hidden'):
    print('  ', dict(s))

print('\n== 搭配 word_collocations ==')
for s in c.execute('select * from word_collocations where word_id=?', (wid,)):
    print('  ', dict(s))

print('\n== 朗文释义 word_defs ==')
for s in c.execute('select * from word_defs where word_id=? limit 6', (wid,)):
    print('  ', dict(s))

print('\n== 单词本 user_words ==')
for s in c.execute('select * from user_words where word_id=?', (wid,)):
    print('  ', dict(s))

print('\n== 学习流水 study_logs ==')
for s in c.execute('select * from study_logs where word_id=? order by id', (wid,)):
    print('  ', dict(s))
print('  合计', c.execute('select count(*) from study_logs where word_id=?', (wid,)).fetchone()[0])

print('\n== 测验记录 quiz_records ==')
for s in c.execute('select * from quiz_records where word_id=? order by id', (wid,)):
    print('  ', dict(s))

print('\n== 话题覆盖 theme_overrides ==')
for s in c.execute('select * from theme_overrides'):
    print('  ', dict(s))