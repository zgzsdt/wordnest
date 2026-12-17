# 往「阅读替换」里补「增加」族：增加类补齐 + 单开「加强」类
import sqlite3, os, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
p = os.path.join(ROOT, 'words.db')
c = sqlite3.connect(p)
c.row_factory = sqlite3.Row
now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')

ROWS = [
    # cat, term, zh, note, tone
    ('增加', 'increase', '增加；增长', '最通用的“增加”，可及物可不及物；另见「上升」组', '褒'),
    ('增加', 'enlarge', '扩大；放大', '规模、体积变大（enlarge the photo）；抽象多用 expand', '褒'),
    ('增加', 'extend', '延伸；扩展', '范围、时间拉长（extend the deadline）', '褒'),
    ('增加', 'accumulate', '积累；累积', '一点点攒起来（accumulate wealth / evidence）', '褒'),
    ('增加', 'multiply', '成倍增加', '数量倍增；也指繁殖', '褒'),
    ('增加', 'amplify', '放大；增强', '声音、效果、影响被放大', '褒'),
    ('增加', 'mount', '增加；攀升', '书面语，压力 / 费用 / 证据不断上升', '褒'),
    ('加强', 'strengthen', '加强；巩固', '关系、结构、体魄（strengthen ties）', '褒'),
    ('加强', 'intensify', '加强；加剧', '程度加深（intensify efforts / tension）', '褒'),
    ('加强', 'heighten', '提高；加剧', '意识、紧张、期待（heighten awareness）', '褒'),
    ('加强', 'reinforce', '加强；巩固', '观点、印象、结构（reinforce the idea）', '褒'),
]

added, skipped = [], []
for cat, term, zh, note, tone in ROWS:
    if c.execute("select 1 from reading_synonyms where cat=? and term=? collate nocase",
                 (cat, term)).fetchone():
        skipped.append((cat, term))
        continue
    wid = c.execute("select id from words where word=? collate nocase", (term,)).fetchone()
    c.execute("INSERT INTO reading_synonyms(cat, term, zh, note, word_id, created_at, tone) "
              "VALUES (?,?,?,?,?,?,?)",
              (cat, term, zh, note, wid['id'] if wid else None, now, tone))
    added.append((cat, term, wid['id'] if wid else None))
c.commit()

print('新增 %d 条：' % len(added))
for x in added:
    print('  +', x)
if skipped:
    print('已存在跳过 %d 条：%s' % (len(skipped), skipped))

print('\n== 现在「增加」类 ==')
for r in c.execute("select term,zh,tone from reading_synonyms where cat='增加' order by id"):
    print('  ', r['term'], '|', r['zh'], '|', r['tone'])
print('\n== 现在「加强」类 ==')
for r in c.execute("select term,zh,tone from reading_synonyms where cat='加强' order by id"):
    print('  ', r['term'], '|', r['zh'], '|', r['tone'])
print('\n总计 %d 条' % c.execute('select count(*) from reading_synonyms').fetchone()[0])