import sqlite3

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

ok = True
rows = c.execute(
    "select id, word, theme from words where ','||theme||',' like '%,镜像词,%' "
    "order by word collate nocase").fetchall()
print(f"镜像词 共 {len(rows)} 词")
if len(rows) != 35:
    ok = False
    print("  !! 数量不是 35")

for r in rows:
    parts = [p for p in (r["theme"] or "").split(",") if p]
    if len(parts) != len(set(parts)):
        ok = False
        print(f"  !! {r['word']} 话题重复：{r['theme']}")
    subs = [p for p in parts if p.startswith("镜像词·")]
    if len(subs) != 1:
        ok = False
        print(f"  !! {r['word']} 子话题数={len(subs)}：{r['theme']}")

# 子话题归属与字母数是否一致
bad = c.execute(
    "select word, length(word) n, theme from words "
    "where ','||theme||',' like '%,镜像词·三字母,%' and length(word)<>3").fetchall()
for b in bad:
    ok = False
    print(f"  !! 三字母里混进了 {b['word']}({b['n']})")
bad2 = c.execute(
    "select word, length(word) n from words "
    "where ','||theme||',' like '%,镜像词·四字母以上,%' and length(word)<4").fetchall()
for b in bad2:
    ok = False
    print(f"  !! 四字母以上里混进了 {b['word']}({b['n']})")

# override 是否同步
ov = c.execute("select count(*) from theme_overrides where themes like '%镜像词%'").fetchone()[0]
print(f"theme_overrides 里带镜像词的：{ov} 条")
if ov != 35:
    ok = False
    print("  !! override 没同步全")

# 有没有词被误伤（原本话题被清空）
empty = c.execute("select count(*) from words where coalesce(theme,'')=''").fetchone()[0]
print(f"全库无话题词数：{empty}")
print("\n结论：", "全部通过" if ok else "有问题，见上面 !!")
c.close()