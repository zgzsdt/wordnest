import sqlite3
c = sqlite3.connect("words.db")
total = c.execute("select count(*) from words").fetchone()[0]
cover = c.execute("select count(*) from words where coalesce(theme,'')<>''").fetchone()[0]
print(f"全库 {total}，已挂话题 {cover}，未挂 {total-cover}\n")

print("== 未挂话题词按 pos 分布（前 40） ==")
for p, n in c.execute("select pos, count(*) n from words where coalesce(theme,'')='' group by pos order by n desc limit 40"):
    print(f"  {n:>5}  {p or '(空)'}")

print("\n== 未挂话题词里，pos 命中现有话题二级类的数量 ==")
# 现有话题用到的二级类
for t in ["政治与外交","金融与经济","医学与健康","科技与人工智能","旅游与文化","地理与地貌",
          "动物与昆虫","农业与畜牧","天气与气候","生态与环境","植物与植被","光与火","天文与宇宙","人物与传记"]:
    rows = c.execute("""
      select pos, count(*) n from words where coalesce(theme,'')='' and pos in (
        select distinct pos from words where ','||theme||',' like ?) group by pos
    """, (f"%,{t},%",)).fetchall()
    if rows:
        print(f"  {t}: {sum(r[1] for r in rows)} 个  {[(r[0],r[1]) for r in rows]}")
c.close()