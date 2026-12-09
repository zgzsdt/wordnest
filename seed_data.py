# -*- coding: utf-8 -*-
"""种子数据：词根词缀、考研精讲词（一义多词 / 常见搭配）、阅读文章、演示账号。

数据口径
--------
* 基础词表（5657 词）来自项目里已有的 netem / aseeker 词表导入结果，不在这里重复。
* 这里补的是"精讲"层：一个词多个义项、每个义项挂近义词、再挂常见搭配，
  让 word_senses / word_synonyms / word_collocations 三张子表真正有数据。
* 每条近义词都写明对应哪个义项（sense_no），入库时换算成 sense_id 外键。
"""

# ---------------------------------------------------------------------
# 词根词缀：prefix / root / suffix
# ---------------------------------------------------------------------
SEED_AFFIXES = [
    ("prefix", "re", "再，重新"), ("prefix", "pre", "预先，前"),
    ("prefix", "un", "不，无"), ("prefix", "dis", "不，分开"),
    ("prefix", "im", "不，向内"), ("prefix", "in", "不，向内"),
    ("prefix", "ex", "向外，前任"), ("prefix", "ab", "离开"),
    ("prefix", "sub", "在下，次"), ("prefix", "over", "过度，在上"),
    ("prefix", "under", "不足，在下"), ("prefix", "inter", "之间"),
    ("prefix", "trans", "跨越"), ("prefix", "mis", "错误"),
    ("prefix", "anti", "反对"), ("prefix", "pro", "支持，向前"),
    ("prefix", "com", "共同"), ("prefix", "con", "共同"),
    ("prefix", "co", "共同"), ("prefix", "de", "向下，去除"),
    ("prefix", "en", "使"), ("prefix", "fore", "预先"),
    ("prefix", "micro", "微小"), ("prefix", "multi", "多"),
    ("prefix", "non", "非"), ("prefix", "out", "超出"),
    ("prefix", "post", "后"), ("prefix", "super", "超"),
    ("prefix", "sur", "超过"), ("prefix", "tele", "远"),
    ("prefix", "auto", "自己"), ("prefix", "bi", "二，双"),
    ("prefix", "tri", "三"), ("prefix", "semi", "半"),
    ("suffix", "tion", "名词后缀"), ("suffix", "sion", "名词后缀"),
    ("suffix", "ment", "名词后缀"), ("suffix", "ness", "名词后缀"),
    ("suffix", "ity", "名词后缀"), ("suffix", "able", "可…的"),
    ("suffix", "ible", "可…的"), ("suffix", "ful", "充满…的"),
    ("suffix", "ous", "具有…的"), ("suffix", "al", "…的"),
    ("suffix", "ive", "…性质的"), ("suffix", "ic", "…的"),
    ("suffix", "less", "无…的"), ("suffix", "ly", "…地"),
    ("suffix", "er", "…的人或物"), ("suffix", "or", "…的人或物"),
    ("suffix", "ist", "…的人"), ("suffix", "ee", "被…的人"),
    ("suffix", "en", "使变成"), ("suffix", "ize", "使…化"),
    ("suffix", "ify", "使…"), ("suffix", "ing", "动作/状态"),
    ("suffix", "ed", "…的"), ("suffix", "ship", "身份/关系"),
    ("suffix", "hood", "身份/时期"), ("suffix", "age", "状态/费用"),
    ("suffix", "ant", "…的人/…的"), ("suffix", "ent", "…的人/…的"),
    ("suffix", "ance", "名词后缀"), ("suffix", "ence", "名词后缀"),
    ("root", "spect", "看"), ("root", "dict", "说"),
    ("root", "tract", "拉，拖"), ("root", "port", "搬运"),
    ("root", "form", "形状"), ("root", "vis", "看"),
    ("root", "vid", "看"), ("root", "graph", "写，画"),
    ("root", "duc", "引导"), ("root", "duct", "引导"),
    ("root", "ject", "投掷"), ("root", "pos", "放置"),
    ("root", "fer", "带来"), ("root", "ven", "来"),
    ("root", "mit", "送"), ("root", "miss", "送"),
    ("root", "cap", "拿，抓"), ("root", "cept", "拿"),
    ("root", "fact", "做"), ("root", "fac", "做"),
    ("root", "fic", "做"), ("root", "ped", "脚"),
    ("root", "aud", "听"), ("root", "cred", "相信"),
    ("root", "bio", "生命"), ("root", "geo", "地"),
    ("root", "cycl", "圆，环"), ("root", "manu", "手"),
    ("root", "scrib", "写"), ("root", "script", "写"),
    ("root", "struct", "建造"), ("root", "temp", "时间"),
    ("root", "terr", "地"), ("root", "vac", "空"),
    ("root", "viv", "生命"), ("root", "mort", "死"),
    ("root", "nov", "新"), ("root", "prim", "第一"),
    ("root", "ann", "年"), ("root", "loc", "地方"),
    ("root", "log", "说，学"), ("root", "meter", "测量"),
    ("root", "min", "小"), ("root", "nav", "船"),
    ("root", "nomin", "名字"), ("root", "opt", "选择"),
    ("root", "path", "情感，疾病"), ("root", "pel", "推"),
    ("root", "pend", "悬挂"), ("root", "press", "压"),
    ("root", "rupt", "断裂"), ("root", "san", "健康"),
    ("root", "sequ", "跟随"), ("root", "sid", "坐"),
    ("root", "sist", "站立"), ("root", "sol", "太阳"),
    ("root", "spir", "呼吸"), ("root", "stat", "站立"),
    ("root", "tain", "保持"), ("root", "ten", "保持"),
    ("root", "tend", "伸展"), ("root", "tens", "伸展"),
    ("root", "text", "编织"), ("root", "val", "价值"),
    ("root", "var", "变化"), ("root", "vert", "转"),
    ("root", "vers", "转"), ("root", "voc", "声音，叫"),
    ("root", "volv", "滚，转"), ("root", "cess", "走，去"),
    ("root", "ced", "走，去"), ("root", "ceed", "走，去"),
    ("root", "cede", "走，去"), ("root", "gress", "走"),
    ("root", "bene", "好，善"),
]

# ---------------------------------------------------------------------
# 精讲词：30 个考研核心词
#   senses      (词性, 释义, 例句, 例句翻译)
#   synonyms    (义项序号, 近义词, 近义词释义)
#   collocations(短语, 释义, 例句, 例句翻译, 关联义项序号)
# ---------------------------------------------------------------------
CURATED = {
    "abandon": {
        "phonetic": "/əˈbændən/", "pos": "v./n.", "level": "考研",
        "meaning": "放弃；抛弃；放纵",
        "senses": [
            ("v.", "放弃，中止", "They abandoned the experiment halfway.", "他们中途放弃了实验。"),
            ("v.", "抛弃，遗弃", "The crew abandoned the sinking ship.", "船员们弃离了下沉的船。"),
            ("n.", "放纵，放任", "She danced with wild abandon.", "她尽情放纵地跳舞。"),
        ],
        "synonyms": [(1, "give up", "v. 放弃"), (1, "relinquish", "v. 放弃（权利、控制）"),
                     (2, "desert", "v. 抛弃，遗弃"), (2, "forsake", "v. 遗弃，舍弃")],
        "collocations": [
            ("abandon oneself to", "沉溺于，纵情于", "He abandoned himself to despair.", "他陷入绝望之中。", 3),
            ("with abandon", "尽情地，放任地", "The children played with abandon.", "孩子们尽情地玩耍。", 3),
        ],
    },
    "access": {
        "phonetic": "/ˈækses/", "pos": "n./v.", "level": "考研",
        "meaning": "通道；使用权；访问",
        "senses": [
            ("n.", "通道，入口", "The only access to the village is by boat.", "进村的唯一通道是坐船。"),
            ("n.", "使用权，接触机会", "Students have free access to the library.", "学生可以免费使用图书馆。"),
            ("v.", "访问，存取（数据）", "Only staff can access the database.", "只有员工能访问这个数据库。"),
        ],
        "synonyms": [(2, "entry", "n. 进入；入口"), (2, "admission", "n. 准入，进入许可"),
                     (3, "retrieve", "v. 检索，取回")],
        "collocations": [
            ("have access to", "有权使用，可以接触", "Everyone should have access to education.", "人人都应享有受教育的权利。", 2),
            ("gain access to", "获得…的访问权", "Hackers gained access to the system.", "黑客获得了系统的访问权限。", 3),
        ],
    },
    "abstract": {
        "phonetic": "/ˈæbstrækt/", "pos": "adj./n./v.", "level": "考研",
        "meaning": "抽象的；摘要；提取",
        "senses": [
            ("adj.", "抽象的", "Freedom is an abstract concept.", "自由是一个抽象的概念。"),
            ("n.", "摘要，梗概", "Read the abstract before the full text.", "读全文之前先读摘要。"),
            ("v.", "提取，抽取", "They abstracted data from the records.", "他们从记录中提取数据。"),
        ],
        "synonyms": [(1, "theoretical", "adj. 理论的"), (1, "conceptual", "adj. 概念的"),
                     (2, "summary", "n. 摘要，概要"), (3, "extract", "v. 提取")],
        "collocations": [
            ("in the abstract", "抽象地，理论上", "The plan works in the abstract.", "这个计划理论上行得通。", 1),
            ("abstract concept", "抽象概念", "Justice is an abstract concept.", "正义是一个抽象概念。", 1),
        ],
    },
    "absorb": {
        "phonetic": "/əbˈzɔːrb/", "pos": "v.", "level": "考研",
        "meaning": "吸收；使专注；承受",
        "senses": [
            ("v.", "吸收（液体、光、热）", "Black cloth absorbs light.", "黑布吸收光线。"),
            ("v.", "使全神贯注", "He was absorbed in his research.", "他全神贯注于研究。"),
            ("v.", "承受，消化（成本、冲击）", "The company absorbed the losses.", "公司承担了亏损。"),
        ],
        "synonyms": [(1, "assimilate", "v. 吸收；同化"), (1, "soak up", "v. 吸收，摄取"),
                     (2, "engross", "v. 使全神贯注")],
        "collocations": [
            ("be absorbed in", "全神贯注于", "She was absorbed in her novel.", "她沉浸在小说里。", 2),
            ("absorb the cost", "承担成本", "The firm absorbed the extra cost.", "公司承担了额外成本。", 3),
        ],
    },
    "abundant": {
        "phonetic": "/əˈbʌndənt/", "pos": "adj.", "level": "考研",
        "meaning": "丰富的，充裕的",
        "senses": [
            ("adj.", "大量的，充足的", "The region has abundant rainfall.", "该地区雨量充沛。"),
            ("adj.", "富于…的（be abundant in）", "The lake is abundant in fish.", "这个湖里鱼很多。"),
        ],
        "synonyms": [(1, "plentiful", "adj. 丰富的，大量的"), (1, "ample", "adj. 充足的"),
                     (1, "copious", "adj. 大量的")],
        "collocations": [
            ("be abundant in", "富于，盛产", "The region is abundant in coal.", "该地区煤炭资源丰富。", 2),
            ("abundant evidence", "大量证据", "There is abundant evidence for the theory.", "支持该理论的证据很充分。", 1),
        ],
    },
    "accommodate": {
        "phonetic": "/əˈkɑːmədeɪt/", "pos": "v.", "level": "考研",
        "meaning": "容纳；适应；提供住宿",
        "senses": [
            ("v.", "容纳，为…提供空间", "The hall can accommodate 500 people.", "这个大厅能容纳五百人。"),
            ("v.", "适应，迁就", "We tried to accommodate the new rules.", "我们努力适应新规定。"),
            ("v.", "为…提供住宿", "The hotel accommodates guests from abroad.", "这家旅馆接待外国客人住宿。"),
        ],
        "synonyms": [(1, "hold", "v. 容纳"), (2, "adapt", "v. 适应"),
                     (3, "lodge", "v. 提供住宿")],
        "collocations": [
            ("accommodate to", "适应于", "The design accommodates to local habits.", "这个设计适应了当地习惯。", 2),
            ("accommodate sb with sth", "向某人提供某物", "They accommodated us with a room.", "他们给我们提供了一间房。", 3),
        ],
    },
    "accumulate": {
        "phonetic": "/əˈkjuːmjəleɪt/", "pos": "v.", "level": "考研",
        "meaning": "积累；堆积",
        "senses": [
            ("v.", "积累（知识、财富）", "He accumulated a large vocabulary.", "他积累了很大的词汇量。"),
            ("v.", "堆积，聚积", "Dust had accumulated on the shelves.", "架子上积了灰。"),
        ],
        "synonyms": [(1, "amass", "v. 积聚"), (1, "build up", "v. 逐步积累"),
                     (2, "pile up", "v. 堆积")],
        "collocations": [
            ("accumulate wealth", "积累财富", "They accumulated wealth over decades.", "他们用几十年积累了财富。", 1),
            ("accumulate experience", "积累经验", "Young teachers need time to accumulate experience.", "年轻教师需要时间积累经验。", 1),
        ],
    },
    "acknowledge": {
        "phonetic": "/əkˈnɑːlɪdʒ/", "pos": "v.", "level": "考研",
        "meaning": "承认；致谢；确认收到",
        "senses": [
            ("v.", "承认（事实）", "He acknowledged his mistake at once.", "他立刻承认了错误。"),
            ("v.", "对…表示感谢", "The author acknowledged her colleagues.", "作者对同事表示了感谢。"),
            ("v.", "确认收到", "Please acknowledge receipt of this letter.", "请确认收到此信。"),
        ],
        "synonyms": [(1, "admit", "v. 承认"), (1, "recognize", "v. 认可，承认"),
                     (3, "confirm", "v. 确认")],
        "collocations": [
            ("acknowledge receipt of", "确认收到", "We acknowledge receipt of your order.", "我们确认收到您的订单。", 3),
            ("be widely acknowledged as", "被普遍认为是", "She is widely acknowledged as an expert.", "她被普遍认为是专家。", 1),
        ],
    },
    "adopt": {
        "phonetic": "/əˈdɑːpt/", "pos": "v.", "level": "考研",
        "meaning": "采用；收养；通过",
        "senses": [
            ("v.", "采用，采取", "The school adopted a new policy.", "学校采用了新政策。"),
            ("v.", "收养", "They adopted a child from the village.", "他们收养了一个村里的孩子。"),
            ("v.", "正式通过（决议）", "The committee adopted the proposal.", "委员会通过了这项提案。"),
        ],
        "synonyms": [(1, "embrace", "v. 欣然采纳"), (2, "take in", "v. 收养"),
                     (3, "approve", "v. 批准，通过")],
        "collocations": [
            ("adopt a policy", "采取政策", "The city adopted a strict policy.", "该市采取了严格的政策。", 1),
            ("adopt an approach", "采用某种方法", "We adopted a data-driven approach.", "我们采用了数据驱动的方法。", 1),
        ],
    },
    "advocate": {
        "phonetic": "/ˈædvəkeɪt/", "pos": "v./n.", "level": "考研",
        "meaning": "提倡；拥护者",
        "senses": [
            ("v.", "提倡，主张", "She advocates a shorter working week.", "她主张缩短每周工作时间。"),
            ("n.", "拥护者，倡导者", "He is a strong advocate of reform.", "他是改革的坚定支持者。"),
        ],
        "synonyms": [(1, "promote", "v. 提倡，推动"), (1, "champion", "v. 支持，拥护"),
                     (2, "supporter", "n. 支持者")],
        "collocations": [
            ("advocate for", "为…发声，主张", "The group advocates for clean air.", "该组织为清洁空气发声。", 1),
            ("a strong advocate of", "…的坚定支持者", "She is an advocate of open data.", "她是开放数据的支持者。", 2),
        ],
    },
    "alternative": {
        "phonetic": "/ɔːlˈtɜːrnətɪv/", "pos": "n./adj.", "level": "考研",
        "meaning": "替代方案；可供替代的",
        "senses": [
            ("n.", "可供选择的事物，替代方案", "We need an alternative to plastic.", "我们需要塑料的替代品。"),
            ("adj.", "可供替代的，另类的", "Alternative energy is growing fast.", "替代能源发展很快。"),
        ],
        "synonyms": [(1, "option", "n. 选择，选项"), (1, "substitute", "n. 替代品"),
                     (2, "alternate", "adj. 备选的")],
        "collocations": [
            ("have no alternative but to", "别无选择只能", "We had no alternative but to wait.", "我们别无选择只能等待。", 1),
            ("alternative energy", "替代能源", "The country invests in alternative energy.", "该国投资替代能源。", 2),
        ],
    },
    "ambiguous": {
        "phonetic": "/æmˈbɪɡjuəs/", "pos": "adj.", "level": "考研",
        "meaning": "模棱两可的，含糊的",
        "senses": [
            ("adj.", "模棱两可的，可作多种解释的", "The wording of the contract is ambiguous.", "合同的措辞模棱两可。"),
            ("adj.", "含糊不清的，不明确的", "His answer was deliberately ambiguous.", "他的回答故意含糊。"),
        ],
        "synonyms": [(1, "vague", "adj. 含糊的"), (1, "equivocal", "adj. 模棱两可的"),
                     (2, "unclear", "adj. 不清楚的")],
        "collocations": [
            ("an ambiguous statement", "含糊的表述", "The report made an ambiguous statement.", "报告作出了含糊的表述。", 2),
            ("remain ambiguous", "仍然不明确", "The outcome remains ambiguous.", "结果仍不明确。", 2),
        ],
    },
    "anticipate": {
        "phonetic": "/ænˈtɪsɪpeɪt/", "pos": "v.", "level": "考研",
        "meaning": "预料；期待",
        "senses": [
            ("v.", "预料，预计", "We anticipate a rise in demand.", "我们预计需求会上升。"),
            ("v.", "期待，盼望", "She anticipated the trip for weeks.", "她盼这次旅行盼了好几周。"),
        ],
        "synonyms": [(1, "foresee", "v. 预见"), (1, "predict", "v. 预测"),
                     (2, "expect", "v. 期待")],
        "collocations": [
            ("anticipate doing sth", "预计做某事", "We anticipate finishing by Friday.", "我们预计周五前完成。", 1),
            ("as anticipated", "正如预料", "As anticipated, prices rose.", "正如预料，价格上涨了。", 1),
        ],
    },
    "apparent": {
        "phonetic": "/əˈpærənt/", "pos": "adj.", "level": "考研",
        "meaning": "明显的；表面上的",
        "senses": [
            ("adj.", "明显的，显而易见的", "It was apparent that she was tired.", "很明显她累了。"),
            ("adj.", "表面上的，貌似的", "His apparent calm hid real fear.", "他表面上的平静掩盖了真实的恐惧。"),
        ],
        "synonyms": [(1, "evident", "adj. 明显的"), (1, "obvious", "adj. 显而易见的"),
                     (2, "seeming", "adj. 表面上的")],
        "collocations": [
            ("it is apparent that", "显而易见", "It is apparent that the plan works.", "显而易见，这个方案有效。", 1),
            ("for no apparent reason", "没有明显原因", "The system failed for no apparent reason.", "系统无缘无故地出故障了。", 2),
        ],
    },
    "approach": {
        "phonetic": "/əˈproʊtʃ/", "pos": "n./v.", "level": "考研",
        "meaning": "方法；接近；着手处理",
        "senses": [
            ("n.", "方法，途径", "We need a new approach to the problem.", "我们需要解决这个问题的新方法。"),
            ("v.", "接近，靠近", "Winter is approaching.", "冬天临近了。"),
            ("v.", "着手处理，对付", "The team approached the task carefully.", "团队谨慎地着手这项任务。"),
        ],
        "synonyms": [(1, "method", "n. 方法"), (2, "near", "v. 接近"),
                     (3, "tackle", "v. 处理，应对")],
        "collocations": [
            ("an approach to", "解决…的方法", "This is an approach to teaching grammar.", "这是一种教语法的方法。", 1),
            ("approach a problem", "处理问题", "We should approach the problem step by step.", "我们应一步步处理这个问题。", 3),
        ],
    },
    "assess": {
        "phonetic": "/əˈses/", "pos": "v.", "level": "考研",
        "meaning": "评估；估算",
        "senses": [
            ("v.", "评估，评价", "Teachers assess students' progress each term.", "教师每学期评估学生的进步。"),
            ("v.", "估算（价值、损失）", "Experts assessed the damage at $2 million.", "专家估算损失为两百万美元。"),
        ],
        "synonyms": [(1, "evaluate", "v. 评估"), (1, "appraise", "v. 评价，估价"),
                     (2, "estimate", "v. 估算")],
        "collocations": [
            ("assess the impact", "评估影响", "The study assesses the impact of the policy.", "这项研究评估政策的影响。", 1),
            ("assess the risk", "评估风险", "Banks must assess the risk carefully.", "银行必须仔细评估风险。", 2),
        ],
    },
    "assume": {
        "phonetic": "/əˈsuːm/", "pos": "v.", "level": "考研",
        "meaning": "假定；承担；呈现",
        "senses": [
            ("v.", "假定，认为", "Let us assume that the data are correct.", "我们假定这些数据是正确的。"),
            ("v.", "承担（责任、职务）", "She assumed full responsibility for the error.", "她为这个错误承担了全部责任。"),
            ("v.", "呈现，具有（特征）", "The city assumed a new look.", "这座城市呈现出新面貌。"),
        ],
        "synonyms": [(1, "presume", "v. 假定，推测"), (2, "undertake", "v. 承担"),
                     (3, "take on", "v. 呈现")],
        "collocations": [
            ("assume responsibility", "承担责任", "He assumed responsibility for the project.", "他承担了项目的责任。", 2),
            ("assume that", "假定", "I assume that you have read the file.", "我假定你已经读过这个文件。", 1),
        ],
    },
    "attribute": {
        "phonetic": "/əˈtrɪbjuːt/", "pos": "v./n.", "level": "考研",
        "meaning": "把…归因于；属性",
        "senses": [
            ("v.", "把…归因于", "She attributes her success to hard work.", "她把成功归因于努力。"),
            ("n.", "属性，特征", "Patience is a key attribute of a teacher.", "耐心是教师的关键特质。"),
        ],
        "synonyms": [(1, "ascribe", "v. 归因于"), (1, "credit", "v. 把…归于"),
                     (2, "trait", "n. 特征")],
        "collocations": [
            ("attribute A to B", "把 A 归因于 B", "They attribute the delay to bad weather.", "他们把延误归因于恶劣天气。", 1),
            ("be attributed to", "被归因于", "The fall was attributed to weak demand.", "下滑被归因于需求疲软。", 1),
        ],
    },
    "available": {
        "phonetic": "/əˈveɪləbl/", "pos": "adj.", "level": "考研",
        "meaning": "可获得的；有空的",
        "senses": [
            ("adj.", "可获得的，可用的", "Tickets are available at the door.", "门口有票出售。"),
            ("adj.", "有空的，可会见的", "The manager is not available now.", "经理现在没空。"),
        ],
        "synonyms": [(1, "accessible", "adj. 可获得的"), (1, "obtainable", "adj. 可得到的"),
                     (2, "free", "adj. 有空的")],
        "collocations": [
            ("be available to", "可供…使用", "The data are available to all students.", "这些数据供所有学生使用。", 1),
            ("make sth available", "提供某物", "The library makes journals available online.", "图书馆在网上提供期刊。", 1),
        ],
    },
    "aware": {
        "phonetic": "/əˈwer/", "pos": "adj.", "level": "考研",
        "meaning": "意识到的，知道的",
        "senses": [
            ("adj.", "意识到的，察觉到的", "She was aware of the danger.", "她意识到了危险。"),
            ("adj.", "有…意识的，关注的", "The company is environmentally aware.", "这家公司有环保意识。"),
        ],
        "synonyms": [(1, "conscious", "adj. 意识到的"), (1, "mindful", "adj. 留心的"),
                     (2, "alert", "adj. 警觉的")],
        "collocations": [
            ("be aware of", "意识到", "Students should be aware of the rules.", "学生应当了解这些规则。", 1),
            ("become aware that", "意识到", "He became aware that someone was following him.", "他意识到有人在跟着他。", 1),
        ],
    },
    "capacity": {
        "phonetic": "/kəˈpæsəti/", "pos": "n.", "level": "考研",
        "meaning": "容量；能力；职位",
        "senses": [
            ("n.", "容量，容积", "The tank has a capacity of 50 litres.", "这个罐子容量为五十升。"),
            ("n.", "能力，才能", "She has a great capacity for work.", "她工作能力很强。"),
            ("n.", "职位，身份", "He spoke in his capacity as chairman.", "他以主席身份发言。"),
        ],
        "synonyms": [(1, "volume", "n. 容量，体积"), (2, "capability", "n. 能力"),
                     (3, "role", "n. 角色，身份")],
        "collocations": [
            ("at full capacity", "满负荷地", "The factory runs at full capacity.", "工厂满负荷运转。", 1),
            ("the capacity to do", "做…的能力", "Humans have the capacity to adapt.", "人类有适应的能力。", 2),
        ],
    },
    "compensate": {
        "phonetic": "/ˈkɑːmpenseɪt/", "pos": "v.", "level": "考研",
        "meaning": "补偿；抵消",
        "senses": [
            ("v.", "补偿，赔偿", "The airline compensated passengers for the delay.", "航空公司就延误赔偿了乘客。"),
            ("v.", "抵消，弥补", "Hard work can compensate for lack of talent.", "勤奋可以弥补天赋的不足。"),
        ],
        "synonyms": [(1, "reimburse", "v. 报销，补偿"), (1, "repay", "v. 偿还"),
                     (2, "offset", "v. 抵消")],
        "collocations": [
            ("compensate for", "弥补，补偿", "Nothing can compensate for lost time.", "失去的时间无法弥补。", 2),
            ("compensate sb for sth", "就某事赔偿某人", "They compensated us for the damage.", "他们就损失赔偿了我们。", 1),
        ],
    },
    "complex": {
        "phonetic": "/kəmˈpleks/", "pos": "adj./n.", "level": "考研",
        "meaning": "复杂的；综合体；情结",
        "senses": [
            ("adj.", "复杂的，难懂的", "The issue is more complex than it looks.", "这个问题比看起来更复杂。"),
            ("n.", "综合体，建筑群", "They built a sports complex.", "他们建了一个体育中心。"),
            ("n.", "情结，过度的情绪", "He has an inferiority complex.", "他有自卑情结。"),
        ],
        "synonyms": [(1, "complicated", "adj. 复杂的"), (1, "intricate", "adj. 错综复杂的"),
                     (2, "compound", "n. 综合体")],
        "collocations": [
            ("a complex issue", "复杂的问题", "Housing is a complex issue.", "住房是一个复杂的问题。", 1),
            ("inferiority complex", "自卑情结", "Praise can reduce an inferiority complex.", "表扬可以减轻自卑情结。", 3),
        ],
    },
    "concern": {
        "phonetic": "/kənˈsɜːrn/", "pos": "n./v.", "level": "考研",
        "meaning": "担忧；涉及；关切的事",
        "senses": [
            ("n.", "担忧，忧虑", "There is growing concern about air quality.", "人们对空气质量越来越担忧。"),
            ("v.", "涉及，与…有关", "The report concerns food safety.", "这份报告涉及食品安全。"),
            ("n.", "关切的事，重要的事情", "Your health is my main concern.", "你的健康是我最关心的事。"),
        ],
        "synonyms": [(1, "worry", "n. 担忧"), (2, "involve", "v. 涉及"),
                     (3, "priority", "n. 优先考虑的事")],
        "collocations": [
            ("be concerned about", "担心，关切", "Parents are concerned about safety.", "家长担心安全问题。", 1),
            ("as far as … is concerned", "就…而言", "As far as I am concerned, the plan is fine.", "就我而言，这个方案没问题。", 2),
        ],
    },
    "conduct": {
        "phonetic": "/kənˈdʌkt/", "pos": "v./n.", "level": "考研",
        "meaning": "实施；行为；指挥",
        "senses": [
            ("v.", "实施，进行", "They conducted a survey of 500 students.", "他们对五百名学生做了调查。"),
            ("n.", "行为，举止", "His conduct at the meeting was polite.", "他在会上举止得体。"),
            ("v.", "指挥（乐队）；传导", "She conducted the school orchestra.", "她指挥校乐团。"),
        ],
        "synonyms": [(1, "carry out", "v. 实施"), (2, "behavior", "n. 行为"),
                     (3, "direct", "v. 指挥")],
        "collocations": [
            ("conduct a survey", "开展调查", "The team conducted a survey last month.", "团队上个月开展了调查。", 1),
            ("code of conduct", "行为准则", "Every member must follow the code of conduct.", "每位成员都必须遵守行为准则。", 2),
        ],
    },
    "confirm": {
        "phonetic": "/kənˈfɜːrm/", "pos": "v.", "level": "考研",
        "meaning": "证实；确认",
        "senses": [
            ("v.", "证实，证明", "The test confirmed our suspicion.", "检测证实了我们的怀疑。"),
            ("v.", "确认（安排）", "Please confirm your booking by Friday.", "请在周五前确认预订。"),
        ],
        "synonyms": [(1, "verify", "v. 核实，证实"), (1, "validate", "v. 验证"),
                     (2, "acknowledge", "v. 确认")],
        "collocations": [
            ("confirm a booking", "确认预订", "I called to confirm my booking.", "我打电话确认了预订。", 2),
            ("it is confirmed that", "已证实", "It is confirmed that the event will go ahead.", "已证实活动将如期举行。", 1),
        ],
    },
    "consequence": {
        "phonetic": "/ˈkɑːnsəkwens/", "pos": "n.", "level": "考研",
        "meaning": "后果；重要性",
        "senses": [
            ("n.", "结果，后果", "He had to face the consequences of his choice.", "他不得不面对自己选择的后果。"),
            ("n.", "重要性，重大", "The decision is of little consequence.", "这个决定无关紧要。"),
        ],
        "synonyms": [(1, "result", "n. 结果"), (1, "outcome", "n. 结果，结局"),
                     (2, "significance", "n. 重要性")],
        "collocations": [
            ("as a consequence of", "由于…的结果", "Prices rose as a consequence of the war.", "由于战争，物价上涨。", 1),
            ("of little consequence", "无关紧要", "The delay was of little consequence.", "这次延误无关紧要。", 2),
        ],
    },
    "considerable": {
        "phonetic": "/kənˈsɪdərəbl/", "pos": "adj.", "level": "考研",
        "meaning": "相当大的，可观的",
        "senses": [
            ("adj.", "相当大的，可观的", "The project required considerable effort.", "这个项目需要相当大的努力。"),
            ("adj.", "值得考虑的，重要的", "It is a considerable factor in the decision.", "这是决策中一个重要因素。"),
        ],
        "synonyms": [(1, "substantial", "adj. 大量的"), (1, "sizeable", "adj. 相当大的"),
                     (2, "significant", "adj. 重要的")],
        "collocations": [
            ("a considerable amount of", "大量的", "It took a considerable amount of time.", "这花了大量时间。", 1),
            ("considerable influence", "相当大的影响", "The book had considerable influence.", "这本书影响很大。", 2),
        ],
    },
    "consume": {
        "phonetic": "/kənˈsuːm/", "pos": "v.", "level": "考研",
        "meaning": "消耗；消费；吞噬",
        "senses": [
            ("v.", "消耗（能源、时间）", "The old machine consumes a lot of power.", "这台旧机器耗电很多。"),
            ("v.", "消费，吃、喝", "Most families consume less meat now.", "现在多数家庭吃的肉少了。"),
            ("v.", "吞噬，烧毁", "The fire consumed the whole building.", "大火吞噬了整栋楼。"),
        ],
        "synonyms": [(1, "use up", "v. 用尽"), (2, "purchase", "v. 购买"),
                     (3, "devour", "v. 吞噬")],
        "collocations": [
            ("consume energy", "消耗能量", "Data centres consume huge amounts of energy.", "数据中心消耗大量能源。", 1),
            ("time-consuming", "耗时的", "The process is time-consuming.", "这个过程很耗时。", 1),
        ],
    },
    "contribute": {
        "phonetic": "/kənˈtrɪbjuːt/", "pos": "v.", "level": "考研",
        "meaning": "贡献；促成；投稿",
        "senses": [
            ("v.", "贡献，捐助", "Everyone contributed to the fund.", "每个人都向基金捐了款。"),
            ("v.", "促成，是…的原因之一", "Poor sleep contributes to illness.", "睡眠不足会导致疾病。"),
            ("v.", "投稿，撰稿", "She contributes to several magazines.", "她给几家杂志撰稿。"),
        ],
        "synonyms": [(1, "donate", "v. 捐赠"), (2, "lead to", "v. 导致"),
                     (3, "submit", "v. 提交，投稿")],
        "collocations": [
            ("contribute to", "有助于，促成", "Exercise contributes to good health.", "运动有益健康。", 2),
            ("contribute sth to", "把…贡献给", "He contributed his savings to the school.", "他把积蓄捐给了学校。", 1),
        ],
    },
}

# ---------------------------------------------------------------------
# 阅读文章：正文里用 [[word]] 标记可点词，入库时解析成 article_words
# ---------------------------------------------------------------------
ARTICLES = [
    {
        "title": "Why Reading Beats Rote Memorization",
        "subtitle": "第 1 篇 · 考研阅读 · 120 词",
        "level": "考研",
        "body": (
            "Learning English takes time, but a small step every day brings [[beneficial]] results. "
            "Students who read widely build an [[abundant]] vocabulary without noticing it. "
            "Never [[abandon]] your plan, and you will gain the [[ability]] to read, write and speak with confidence. "
            "Every learner needs [[access]] to good materials and the [[capacity]] to [[absorb]] new words. "
            "If you [[assume]] that memory alone is enough, you may [[accumulate]] very little. "
            "A practical [[approach]] is to review each night what you met during the day, "
            "because steady practice will [[contribute]] more than one long session."
        ),
    },
    {
        "title": "The Quiet Power of Daily Practice",
        "subtitle": "第 2 篇 · 考研阅读 · 110 词",
        "level": "考研",
        "body": (
            "Most progress is quiet. Ten minutes a day will [[accumulate]] into a real [[capacity]] to read. "
            "Learners who [[acknowledge]] small gains keep going longer, and they stay [[aware]] of what still "
            "[[concern]]s them. It is easy to [[assume]] that talent decides everything, but the [[consequence]] "
            "of daily practice is [[considerable]]. Do not [[consume]] all your energy in one evening; "
            "a steady [[approach]] will [[contribute]] more than a single long night. "
            "When results seem [[ambiguous]], check the data before you change the plan."
        ),
    },
]

# ---------------------------------------------------------------------
# 演示账号（密码统一 6 位以上；主账号与项目说明一致）
# ---------------------------------------------------------------------
DEMO_USERS = [
    ("26101720725", "26101720725", "王一然"),
    ("wangyiran", "123456", "王一然"),
    ("wangrui", "123456", "王瑞"),
    ("tianyuan", "123456", "田园"),
    ("liwenjing", "123456", "李文晶"),
    ("sunhaiming", "123456", "孙海铭"),
    ("zhaoyinuo", "123456", "赵一诺"),
]

# 主账号默认单词本里放这些词（演示"单词本"不是空的）
BOOK_SEED = [
    "abandon", "access", "abstract", "absorb", "abundant", "accommodate",
    "accumulate", "acknowledge", "adopt", "advocate", "alternative", "ambiguous",
    "anticipate", "apparent", "approach", "assess", "assume", "attribute",
    "available", "aware", "capacity", "compensate", "complex", "concern",
]