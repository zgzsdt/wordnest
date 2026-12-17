import sqlite3
c = sqlite3.connect("words.db")

# 人文与社会思想 现有二级类
HUMAN_POS = {"宗教、信仰与仪式", "语言、文字与符号", "文学、戏剧与影视", "写、读与书面表达",
             "新闻媒体与出版", "书籍、文献与图书馆", "知识、学问与智慧", "信念、观点与哲学思想",
             "历史、传统与文化", "想象、创意与梦想"}
# 社会与发展 现有二级类
SOCIAL_POS = {"变化、发展与趋势", "建筑、房屋与住所", "犯罪、惩罚与监狱", "法律、法规与司法",
              "安全、危险与风险", "合作、分享与联合", "性别、年龄与人口", "工作、就业与职业生涯",
              "社会、群体与公共事务", "教学、学习与培训", "城市、乡村与社区", "学科、课程与学术研究",
              "教育机构与设施", "考试、测验与成绩"}

print("== 未挂话题、但 pos 属于「人文」二级类的候选 ==")
rows = c.execute("select word, meaning, pos from words where coalesce(theme,'')='' and pos in "
                  "(%s) order by word collate nocase" % ",".join("?"*len(HUMAN_POS)), tuple(HUMAN_POS)).fetchall()
for r in rows:
    print(f"  {r[0]:<18} {r[2] or '':<18} {r[1]}")
print("  合计", len(rows))

print("\n== 未挂话题、但 pos 属于「社会」二级类的候选（前 60） ==")
rows = c.execute("select word, meaning, pos from words where coalesce(theme,'')='' and pos in "
                  "(%s) order by word collate nocase" % ",".join("?"*len(SOCIAL_POS)), tuple(SOCIAL_POS)).fetchall()
for r in rows[:60]:
    print(f"  {r[0]:<18} {r[2] or '':<18} {r[1]}")
print("  合计", len(rows), "（只列前 60）")
c.close()