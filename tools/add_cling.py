import shutil
import sqlite3

shutil.copy("words.db", "words.db.before-cling.bak")
print("已备份 → words.db.before-cling.bak")

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

# 1. 是否已存在「坚持」组里的 cling
dup = c.execute(
    "select id from reading_synonyms where cat='坚持' and term='cling' collate nocase"
).fetchone()
print("「坚持」组里已有 cling？", "是，id=" + str(dup["id"]) if dup else "否")

if not dup:
    c.execute(
        """insert into reading_synonyms(cat, term, zh, note, word_id, tone)
           values('坚持','cling','坚持；紧抓不放','cling to 坚持；忠于；另有「抓紧」义，见「抓紧」组',3216,'褒')"""
    )
    c.commit()
    print("已插入 cling → 「坚持」组")

# 2. 复核「坚持」组
print("\n=== 「坚持」组现在的内容 ===")
rows = c.execute(
    "select term, zh, tone, note from reading_synonyms where cat='坚持' order by term collate nocase"
).fetchall()
for i, r in enumerate(rows, 1):
    print(f"  {i:>2}. {r['term']:<12} {r['zh']:<16} {r['tone']} | {r['note']}")

# 3. 与截图 9 词逐一对照
shot = ["cling", "hold", "insist", "persist", "firm", "last", "maintain", "preserve", "soldier"]
have = {r["term"].lower() for r in rows}
print("\n=== 与截图 9 个词对照 ===")
for w in shot:
    print(f"  {w:<10}", "✓ 已收录" if w in have else "✗ 缺失")

# 4. 幂等性：再跑一次不应重复
dup2 = c.execute(
    "select count(*) from reading_synonyms where cat='坚持' and term='cling' collate nocase"
).fetchone()[0]
print("\ncling 在「坚持」组出现次数：", dup2, "（应为 1）")
print("全库总条数：", c.execute("select count(*) from reading_synonyms").fetchone()[0])
c.close()