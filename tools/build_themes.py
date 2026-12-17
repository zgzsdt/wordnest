"""给全库打「考研话题主题」标签，形成第 5 类关系：同主题。

词群图原来只有 义项 / 近义 / 搭配 / 形近 / 反向近义 五种连线，都要求两个词在字面上真有关联。
但读一篇讲"碳排放交易"的文章，`emission`、`allowance`、`quota`、`penalty` 这些词彼此不是近义词，
却总一起出现——这一层是 pos（语义小类）之上的话题大类，单独补一类"同主题"。

129 个 pos 小类归并成 9 个话题，其余（通用动词、形容词、功能词）不打标签。
其中「天文与自然」原本一个话题装了 369 词，太粗，已在 NATURE_THEME 里按词
拆成 动物与昆虫 / 植物与植被 / 农业与畜牧 / 天文与宇宙 / 地理与地貌 /
天气与气候 / 光与火 / 生态与环境 八个话题，词库最终是 16 个话题。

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
    "医学与健康": [
        "健康、疾病与医疗", "人体部位与生理机能", "生命阶段与生老病死",
    ],
}

# 原来「天文与自然」一个话题装了 369 个词，等于把天文、地理、天气、动植物、农业、
# 生态五六个题材压成一摞，翻话题页要滚很久。这 8 个 pos 小类本来就在词库里分好了，
# 只是被归到同一个话题名下；现在直接按词把它们提成 8 个独立话题。
# pos 是粗粒度的（「天文、地理与宇宙」一个 pos 里既有 star 也有 river，
# 「生物、动物与植物」一个 pos 里既有 tiger 也有 tree），所以这里按词逐条指定，
# 不再走 pos 映射。
NATURE_POS = [
    "天文、地理与宇宙", "天气、气候与自然现象", "水、海洋与河流",
    "土地、地形与自然资源", "环境、生态与污染", "生物、动物与植物",
    "火、光与热", "农业、种植与畜牧",
]

NATURE_THEME = {
    "动物与昆虫": [
        "animal", "ant", "ape", "bear", "beast", "bee", "bird", "bull", "butterfly",
        "camel", "cat", "claw", "crab", "crow", "deer", "dinosaur", "dog", "donkey",
        "dove", "dragon", "eagle", "egg", "elephant", "feather", "fish", "flock",
        "fox", "frog", "fur", "hawk", "herd", "horn", "horse", "hound", "insect",
        "ivory", "lamb", "lion", "mammal", "monkey", "monster", "mosquito", "mouse",
        "nest", "owl", "panda", "parasite", "paw", "pet", "pigeon", "predator",
        "prey", "rabbit", "rat", "reptile", "shark", "shell", "snake", "spider",
        "squirrel", "swan", "tail", "tiger", "whale", "wing", "wolf", "worm", "zoo",
        "bug",
    ],
    "植物与植被": [
        "bloom", "blossom", "botany", "bud", "bush", "corn", "crop", "flower",
        "forest", "garden", "grass", "grain", "hedge", "herb", "jungle", "lawn",
        "leaf", "meadow", "mushroom", "oak", "pine", "plant", "reed", "root", "rose",
        "seed", "sprout", "stalk", "stem", "thorn", "tree", "vegetation", "weed",
        "wheat",
    ],
    "农业与畜牧": [
        "acre", "agriculture", "barn", "breed", "cattle", "chicken", "cock", "cow",
        "cultivate", "dairy", "duck", "farm", "farmer", "feed", "fertile",
        "fertiliser", "fertilizer", "field", "goat", "goose", "graze",
        "greenhouse", "harvest", "harvester", "hay", "hen", "hybrid", "irrigate",
        "irrigation", "livestock", "manure", "organic", "orchard", "ox", "pasture",
        "peasant", "pest", "pesticide", "pig", "plantation", "plough", "plow",
        "poultry", "ranch", "reap", "sheep", "shepherd", "sow", "straw", "tame",
        "turkey", "yield",
    ],
    "天文与宇宙": [
        "astronomy", "comet", "cosmic", "daylight", "earth", "eclipse", "galaxy",
        "globe", "lunar", "moon", "orbit", "planet", "satellite", "sky", "solar",
        "star", "sun", "sunrise", "sunshine", "sunset", "universe",
    ],
    "地理与地貌": [
        "barren", "bay", "beach", "bubble", "canal", "cape", "cave", "cliff",
        "coast", "continent", "crust", "desert", "diamond", "ditch", "earthquake",
        "equator", "erosion", "erupt", "fossil", "fountain", "geography", "geology",
        "glacier", "ground", "gulf", "hemisphere", "hill", "horizon", "island",
        "isle", "land", "landscape", "latitude", "longitude", "lake", "mainland", "map",
        "marine", "mineral", "mountain", "mud", "ocean", "ore", "peak", "pebble",
        "peninsula", "pit", "plateau", "polar", "pole", "pond", "pool", "reservoir",
        "ridge", "river", "rock", "sand", "sea", "shore", "slope", "soil", "steep",
        "stone", "stream", "swamp", "tide", "torrent", "tropic", "tropical",
        "valley", "volcano", "water", "waterfall", "wave", "world",
    ],
    "天气与气候": [
        "air", "atmosphere", "blow", "breeze", "chill", "climate", "cloud",
        "cloudy", "cold", "cool", "damp", "dew", "drip", "drought", "drown",
        "flood", "fog", "freeze", "frost", "heat", "hot", "humid", "humidity",
        "hurricane", "lightning", "mist", "moist", "moisture", "rain", "rainbow",
        "shower", "snow", "steam", "storm", "temperature", "thermal", "thunder",
        "typhoon", "ultraviolet", "warm", "warmth", "weather", "wet", "wind",
    ],
    "光与火": [
        "ash", "beam", "blaze", "bright", "burn", "candle", "dark", "dazzle",
        "dim", "extinguish", "fire", "flame", "flare", "flash", "glitter", "glow",
        "ignite", "illuminate", "lamp", "lantern", "light", "radiant", "ray",
        "shade", "shadow", "shine", "smoke", "spark", "sparkle", "torch", "twinkle",
    ],
    "生态与环境": [
        "bacteria", "biology", "carbon", "cell", "clone", "contaminate",
        "coronavirus", "creature", "ecology", "ecosystem", "embryo", "emission",
        "environment", "exploit", "extinct", "extinction", "garbage", "gene",
        "genetic", "germ", "habitat", "junk", "litter", "natural", "nature",
        "organism", "ozone", "petroleum", "pollute", "pollution", "recycle",
        "renewable", "reproduce", "resource", "rubbish", "smog", "species",
        "sustainable", "tissue", "toxic", "trash", "waste", "wild",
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

    # 手工覆盖表（编辑弹窗里挑的分类）。脚本单独跑时这里也要建，否则下面读不到
    conn.execute("""
    CREATE TABLE IF NOT EXISTS theme_overrides (
        word_id    INTEGER PRIMARY KEY REFERENCES words(id) ON DELETE CASCADE,
        themes     TEXT NOT NULL DEFAULT '',
        updated_at TEXT DEFAULT (datetime('now','localtime'))
    )""")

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

    # 自查三：细分话题里一个词只能属一个话题，且词必须真的在库
    owner, clash, absent = {}, [], []
    for theme, ws in NATURE_THEME.items():
        for w in ws:
            if w in owner:
                clash.append(f"{w}({owner[w]} / {theme})")
            owner[w] = theme
            if not conn.execute("SELECT 1 FROM words WHERE lower(word)=?", (w,)).fetchone():
                absent.append(f"{w}({theme})")
    if clash:
        print("!! 同一个词被分进两个话题：", ", ".join(clash))
        sys.exit(1)
    print(f"细分话题 {len(NATURE_THEME)} 个，覆盖 {len(owner)} 词，"
          f"一词多归 {len(clash)} 个，不在库 {len(absent)} 个"
          + ("：" + ", ".join(absent) if absent else ""))

    # 自查四：原「天文与自然」的 8 个 pos 下的词，必须被细分话题全部接住，
    # 否则那些词会从话题页里凭空消失（不是「没有主题」，是「本该有却没打上」）
    ph = ",".join("?" * len(NATURE_POS))
    pos_words = [r["word"] for r in conn.execute(
        f"SELECT word FROM words WHERE pos IN ({ph})", NATURE_POS)]
    leftover = [w for w in pos_words if w.lower() not in owner]
    print(f"原 8 个 pos 共 {len(pos_words)} 词，未被细分话题接住 {len(leftover)} 个"
          + ("：" + ", ".join(leftover) if leftover else ""))
    if leftover:
        sys.exit(1)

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

    print("\n--- 天文与自然拆成细分话题 ---")
    for theme, ws in NATURE_THEME.items():
        hit = skip = 0
        for w in ws:
            row = conn.execute("SELECT id, theme FROM words WHERE lower(word)=?", (w,)).fetchone()
            if not row:
                continue
            parts = [p for p in (row["theme"] or "").split(",") if p]
            if theme in parts:
                skip += 1
                continue
            parts.append(theme)
            conn.execute("UPDATE words SET theme=? WHERE id=?", (",".join(parts), row["id"]))
            hit += 1
        print(f"  {theme:<10} {hit + skip:3d} 词（新增 {hit}，已有 {skip}）")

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

    # 最后一步：把用户在编辑弹窗里亲手定过话题的词覆盖回去。
    # 这一句不做的话，上面 UPDATE words SET theme='' 会把手工调整一起清掉。
    print("\n--- 回填手工改过话题的词 ---")
    ovr = conn.execute("SELECT word_id, themes FROM theme_overrides").fetchall()
    applied = stale = 0
    for r in ovr:
        if conn.execute("SELECT 1 FROM words WHERE id=?", (r["word_id"],)).fetchone():
            conn.execute("UPDATE words SET theme=? WHERE id=?", (r["themes"] or "", r["word_id"]))
            applied += 1
        else:
            stale += 1
    conn.commit()
    print(f"  {applied} 个词按手工设置回填" + (f"，{stale} 条指向已删除的词" if stale else ""))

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