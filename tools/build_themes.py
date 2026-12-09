"""给全库打「考研话题主题」标签，形成第 5 类关系：同主题。

词群图原来只有 义项 / 近义 / 搭配 / 形近 / 反向近义 五种连线，都要求两个词在字面上真有关联。
但读一篇讲"碳排放交易"的文章，`emission`、`allowance`、`quota`、`penalty` 这些词彼此不是近义词，
却总一起出现——这一层是 pos（语义小类）之上的话题大类，单独补一类"同主题"。

129 个 pos 小类归并成 9 个话题，其余（通用动词、形容词、功能词）不打标签。

用法：
    .venv\\Scripts\\python.exe tools\\build_themes.py --dry
    .venv\\Scripts\\python.exe tools\\build_themes.py
"""
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "words.db")
DRY = "--dry" in sys.argv

# 话题 -> 归到它名下的 pos 小类
# 只收「在某个话题的文章里会成片出现」的小类；副词、介词、数词、通用动词/形容词、
# 空间位置、程度数量这类纯语法层的小类不打标签，否则每个主题都会变成半座词库。
THEME_MAP = {
    "金融与经济": [
        "金钱、银行与金融", "经济、产业与财政", "贸易、市场与买卖",
        "价格、价值与财富", "商业、公司与经营", "管理、组织与职场行为",
    ],
    "政治与外交": [
        "政治、政府与制度", "外交、国际关系与条约", "国家、民族与地区",
        "领导、权力与服从", "军事、战争与武器", "冲突、竞争与斗争",
    ],
    "人物与传记": [
        "人物身份与社会角色", "职业与职位", "性格与品性", "家庭与亲属关系",
        "情绪与情感", "外貌、服饰与打扮",
    ],
    "社会与发展": [
        "社会、群体与公共事务", "城市、乡村与社区", "变化、发展与趋势",
        "性别、年龄与人口", "法律、法规与司法", "犯罪、惩罚与监狱",
        "建筑、房屋与住所", "安全、危险与风险", "合作、分享与联合",
        "工作、就业与职业生涯", "教学、学习与培训", "学科、课程与学术研究",
        "教育机构与设施", "考试、测验与成绩",
    ],
    "旅游与文化": [
        "旅行、旅游与行程", "艺术、音乐与美术", "娱乐、游戏与休闲",
        "食物、饮料与饮食", "烹饪、厨房与餐饮行为", "交通、运输与车辆",
        "道路、路线与方向", "体育、运动与竞赛",
    ],
    "科技与人工智能": [
        "计算机、软件与互联网", "科学、技术与发明", "能源、燃料与电力",
        "工业、制造与工厂", "通讯、邮政与联络",
        "工具、器械与设备", "材料、原料与物质", "物理、化学与实验",
        "数学、数量与计算",
    ],
    "人文与社会思想": [
        "文学、戏剧与影视", "信念、观点与哲学思想", "知识、学问与智慧",
        "宗教、信仰与仪式", "语言、文字与符号", "历史、传统与文化",
        "书籍、文献与图书馆", "写、读与书面表达", "新闻媒体与出版",
        "想象、创意与梦想",
    ],
    "天文与自然": [
        "天文、地理与宇宙", "天气、气候与自然现象", "水、海洋与河流",
        "土地、地形与自然资源", "环境、生态与污染", "生物、动物与植物",
        "火、光与热", "农业、种植与畜牧",
    ],
    "医学与健康": [
        "健康、疾病与医疗", "人体部位与生理机能", "生命阶段与生老病死",
    ],
}


# 按 pos 打主主题会把「职业与职位」「人物身份与社会角色」这类跨话题的小类压成一种人，
# 但 president 该在政治里、doctor 该在医学里。这里按词补一条副主题（一词可属多主题，
# 库内存成「金融与经济,政治与外交」），图上就是真正的多向链接。
OVERRIDE = {
    "政治与外交": ["president", "chancellor", "minister", "mayor", "secretary", "senator",
                "chairman", "deputy", "official", "statesman", "emperor", "monarch",
                "prince", "princess", "queen", "lord", "congress", "parliament", "senate",
                "cabinet", "diplomat", "embassy", "treaty", "sanction", "referendum",
                "ballot", "campaign", "lobby", "legislator", "politician", "regime",
                "sovereignty", "constitution", "amendment", "veto", "impeachment", "civilian"],
    "医学与健康": ["doctor", "dentist", "nurse", "surgeon", "practitioner", "physician",
                "clinic", "surgery", "diagnosis", "therapy", "vaccine", "symptom",
                "infection", "patient", "hospital", "ward", "remedy", "cure", "disease",
                "epidemic", "pandemic", "hygiene", "nutrition", "obesity", "immune", "chronic"],
    "科技与人工智能": ["engineer", "technician", "scientist", "astronaut", "electrician",
                  "mechanic", "operator", "software", "hardware", "algorithm", "database",
                  "server", "network", "browser", "encryption", "robot", "automation",
                  "digital", "cyber", "sensor", "drone", "satellite", "laser", "chip",
                  "cloud", "platform", "program", "code", "virtual", "artificial",
                  "intelligence", "machine", "neural"],
    "金融与经济": ["accountant", "merchant", "dealer", "cashier", "executive", "manager",
                "consultant", "investment", "inflation", "recession", "deficit", "revenue",
                "budget", "debt", "mortgage", "loan", "credit", "interest", "stock",
                "bond", "dividend", "asset", "currency", "export", "import", "entrepreneur",
                "monopoly", "merger", "audit", "bankruptcy", "subsidy", "tariff"],
    "社会与发展": ["lawyer", "attorney", "magistrate", "detective", "teacher", "professor",
                "tutor", "headmaster", "dean", "librarian", "historian", "fireman",
                "citizen", "landlord", "tenant", "neighbor", "pupil", "undergraduate",
                "volunteer", "participant", "member"],
    "人文与社会思想": ["writer", "author", "artist", "musician", "painter", "actor", "critic",
                  "correspondent", "spokesman", "poet", "poetry", "literature", "philosophy",
                  "religion", "ritual", "myth", "legend", "drama", "gallery", "exhibition",
                  "sculpture", "portrait"],
    "旅游与文化": ["chef", "waiter", "attendant", "steward", "porter", "pilot", "sailor",
                "captain", "driver", "coach", "museum", "festival", "cuisine", "resort",
                "itinerary", "souvenir", "landmark", "monument", "architecture"],
    "天文与自然": ["carbon", "emission", "greenhouse", "ecosystem", "habitat", "extinction",
                "drought", "flood", "hurricane", "earthquake", "volcano", "glacier",
                "erosion", "pollution", "recycle", "sustainable", "renewable", "solar",
                "fossil", "petroleum", "atmosphere", "ozone", "farmer", "peasant"],
}


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row

    # 建列（db.py 的迁移在服务启动时跑，脚本单独跑要先自己补上）
    cols = [r[1] for r in conn.execute("PRAGMA table_info(words)")]
    if "theme" not in cols:
        conn.execute("ALTER TABLE words ADD COLUMN theme TEXT DEFAULT ''")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_words_theme ON words(theme)")
        conn.commit()
        print("已加列 words.theme")

    # 自查一：一个 pos 只能属于一个主题，否则统计会重
    seen, dup = {}, []
    for theme, poses in THEME_MAP.items():
        for p in poses:
            if p in seen:
                dup.append((p, seen[p], theme))
            seen[p] = theme
    if dup:
        print("!! pos 重复归属：", dup)
        sys.exit(1)
    print(f"主题 {len(THEME_MAP)} 个，映射 pos {len(seen)} 个，无重复归属")

    # 自查二：OVERRIDE 里的词必须真的在库
    missing = []
    for theme, ws in OVERRIDE.items():
        for w in ws:
            if not conn.execute("SELECT 1 FROM words WHERE lower(word)=?", (w.lower(),)).fetchone():
                missing.append(f"{w}({theme})")
    print(f"OVERRIDE 词 {sum(len(v) for v in OVERRIDE.values())} 个，不在库 {len(missing)} 个"
          + ("：" + ", ".join(missing) if missing else ""))

    if DRY:
        print("（--dry，不写库）")
        conn.close()
        return

    conn.execute("UPDATE words SET theme=''")
    print("\n--- 按 pos 打主主题 ---")
    for theme, poses in THEME_MAP.items():
        ph = ",".join("?" * len(poses))
        n = conn.execute(f"UPDATE words SET theme=? WHERE pos IN ({ph})",
                         [theme] + poses).rowcount
        print(f"  {theme:<10} {n:4d} 词")

    print("\n--- 按词补副主题 ---")
    for theme, ws in OVERRIDE.items():
        hit = skip = 0
        for w in ws:
            row = conn.execute("SELECT id, theme FROM words WHERE lower(word)=?", (w.lower(),)).fetchone()
            if not row:
                continue
            parts = [p for p in (row["theme"] or "").split(",") if p]
            if theme in parts:
                skip += 1
                continue
            parts.append(theme)
            conn.execute("UPDATE words SET theme=? WHERE id=?", (",".join(parts), row["id"]))
            hit += 1
        print(f"  {theme:<10} 新增 {hit:3d} 词（已有 {skip}）")
    conn.commit()

    print("\n--- 落库后统计（一词多主题会重复计入） ---")
    rows = conn.execute("SELECT theme FROM words WHERE theme<>''").fetchall()
    cnt = {}
    for r in rows:
        for p in r["theme"].split(","):
            if p:
                cnt[p] = cnt.get(p, 0) + 1
    for k, v in sorted(cnt.items(), key=lambda x: -x[1]):
        print(f"  {k:<10} {v:4d}")
    multi = conn.execute("SELECT COUNT(*) FROM words WHERE theme LIKE '%,%'").fetchone()[0]
    covered = conn.execute("SELECT COUNT(*) FROM words WHERE theme<>''").fetchone()[0]
    allw = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]
    print(f"  有主题 {covered} / 全库 {allw}（{covered * 100 // allw}%），其中跨 {multi} 词属两个以上主题")
    print(f"  其余 {allw - covered} 词是通用动词/副词/介词，本就不该打话题标签")
    conn.close()


if __name__ == "__main__":
    main()