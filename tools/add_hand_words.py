# -*- coding: utf-8 -*-
"""把三张手写笔记里词库还没有的实词补进词库（词条 + 义项）。

只补实词；go up / step up / play a role in 这类短语不进词库，
reading_synonyms 允许 word_id 为空，点一下复制原文就够了。
可重复跑，已存在的跳过。
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")

# (word, phonetic, pos, meaning, example, example_zh)
WORDS = [
    ("markedly", "/ˈmɑːkɪdli/", "adv.", "显著地",
     "House prices rose markedly in the last quarter.",
     "上季度房价显著上涨。"),
    ("dramatically", "/drəˈmætɪkli/", "adv.", "急剧地；戏剧性地",
     "The cost of solar panels has fallen dramatically.",
     "太阳能板的成本大幅下降。"),
    ("drastically", "/ˈdræstɪkli/", "adv.", "大幅度地；激烈地",
     "The government cut spending drastically.",
     "政府大幅削减了开支。"),
    ("sharply", "/ˈʃɑːpli/", "adv.", "急剧地；尖锐地",
     "Sales fell sharply after the holiday.",
     "假期过后销量急剧下滑。"),
    ("considerably", "/kənˈsɪdərəbli/", "adv.", "相当大地；颇",
     "The situation has improved considerably.",
     "情况已经大为好转。"),
    ("widen", "/ˈwaɪdn/", "v.", "加宽；扩大",
     "The gap between rich and poor has widened.",
     "贫富差距扩大了。"),
    ("expedite", "/ˈekspədaɪt/", "v.", "加快；促进",
     "We will do our best to expedite the process.",
     "我们会尽力加快这个流程。"),
    ("hasten", "/ˈheɪsn/", "v.", "加快；催促",
     "The fall in prices hastened the collapse.",
     "价格下跌加速了崩溃。"),
    ("heavenly", "/ˈhevnli/", "adj.", "天堂般的；极好的",
     "The weather was heavenly.",
     "天气好极了。"),
    ("dominance", "/ˈdɒmɪnəns/", "n.", "主导；支配地位",
     "The company's dominance in the market is unchallenged.",
     "这家公司在市场上的主导地位无人挑战。"),
    ("ascendency", "/əˈsendənsi/", "n.", "优势；支配地位",
     "The party gained ascendency over its rivals.",
     "该党取得了对对手的优势。"),
    ("futurity", "/fjuːˈtjʊərəti/", "n.", "未来；将来",
     "The novel is set in a distant futurity.",
     "这部小说设定在遥远的未来。"),
    ("gloom", "/ɡluːm/", "n.", "暗淡；忧郁",
     "The gloom of the winter months affected everyone.",
     "冬季的阴郁影响了每个人。"),
    ("consequential", "/ˌkɒnsɪˈkwenʃl/", "adj.", "重大的；随之发生的",
     "It was a consequential decision for the company.",
     "这对公司来说是一个重大的决定。"),
    ("honour", "/ˈɒnə(r)/", "n.", "荣誉；尊敬",
     "It was an honour to work with her.",
     "和她共事是一种荣誉。"),
    # ---- 第四批手写（贬义那三页）缺的实词 ----
    ("disadvantage", "/ˌdɪsədˈvɑːntɪdʒ/", "n.", "劣势；不利条件",
     "The main disadvantage of the plan is its cost.",
     "这个计划的主要缺点是成本。"),
    ("faultless", "/ˈfɔːltləs/", "adj.", "无缺点的；完美的",
     "Her performance was faultless.",
     "她的表演无可挑剔。"),
    ("weakness", "/ˈwiːknəs/", "n.", "弱点；虚弱",
     "Everyone has his weaknesses.",
     "每个人都有弱点。"),
    ("crumble", "/ˈkrʌmbl/", "v.", "崩塌；粉碎",
     "The old wall crumbled in the rain.",
     "那堵旧墙在雨中坍塌了。"),
    ("inferiority", "/ɪnˌfɪəriˈɒrəti/", "n.", "劣势；次等",
     "He suffers from a sense of inferiority.",
     "他有自卑感。"),
    ("suspension", "/səˈspenʃn/", "n.", "暂停；悬挂",
     "The suspension of the service lasted a week.",
     "服务暂停了一周。"),
    ("stolidity", "/stəˈlɪdəti/", "n.", "迟钝；麻木",
     "He listened with stolid indifference.",
     "他面无表情地听着。"),
    ("competitor", "/kəmˈpetɪtə(r)/", "n.", "竞争者；对手",
     "Our main competitor has cut its prices.",
     "我们的主要竞争对手降价了。"),
    ("belittle", "/bɪˈlɪtl/", "v.", "贬低；轻视",
     "Don't belittle your own achievements.",
     "别贬低自己的成就。"),
    ("sexist", "/ˈseksɪst/", "adj./n.", "性别歧视的；性别歧视者",
     "The remark was widely criticized as sexist.",
     "这番话被广泛批评为性别歧视。"),
    # ---- 第五批手写（中性那五页）缺的实词 ----
    ("latest", "/ˈleɪtɪst/", "adj.", "最新的；最近的",
     "Have you heard the latest news?",
     "你听到最新消息了吗？"),
    ("charming", "/ˈtʃɑːmɪŋ/", "adj.", "迷人的；有魅力的",
     "She gave us a charming smile.",
     "她给了我们一个迷人的微笑。"),
    ("magnetise", "/ˈmæɡnətaɪz/", "v.", "磁化；吸引",
     "The city magnetises young workers from all over the country.",
     "这座城市吸引着全国各地的年轻工人。"),
    ("commitment", "/kəˈmɪtmənt/", "n.", "承诺；投入",
     "He made a firm commitment to finish the project.",
     "他郑重承诺完成这个项目。"),
    ("qualified", "/ˈkwɒlɪfaɪd/", "adj.", "合格的；有资格的",
     "She is well qualified for the job.",
     "她完全胜任这份工作。"),
    ("rhyme", "/raɪm/", "n./v.", "韵脚；押韵",
     "These two lines do not rhyme.",
     "这两行不押韵。"),
    ("honeymoon", "/ˈhʌnimuːn/", "n.", "蜜月",
     "They spent their honeymoon in Yunnan.",
     "他们在云南度蜜月。"),
    ("treatment", "/ˈtriːtmənt/", "n.", "治疗；处理",
     "He is receiving treatment in hospital.",
     "他正在医院接受治疗。"),
    ("rigor", "/ˈrɪɡə(r)/", "n.", "严格；严谨",
     "The study was carried out with scientific rigor.",
     "这项研究以科学严谨的方式开展。"),
    ("surgical", "/ˈsɜːdʒɪkl/", "adj.", "外科的；精准的",
     "The hospital bought new surgical instruments.",
     "医院采购了新的外科器械。"),
    ("fabrication", "/ˌfæbrɪˈkeɪʃn/", "n.", "制造；捏造",
     "The whole story turned out to be a fabrication.",
     "整个故事原来是捏造的。"),
    ("perception", "/pəˈsepʃn/", "n.", "感知；看法",
     "Public perception of the issue has changed.",
     "公众对这一问题的看法已经改变。"),
    ("projection", "/prəˈdʒekʃn/", "n.", "预测；投影",
     "Sales projections for next year are optimistic.",
     "明年的销售预测很乐观。"),
    ("stabilize", "/ˈsteɪbəlaɪz/", "v.", "使稳定；稳定下来",
     "The government tried to stabilize prices.",
     "政府试图稳定物价。"),
    ("conserve", "/kənˈsɜːv/", "v.", "保存；节约",
     "We must conserve water in summer.",
     "夏天我们必须节约用水。"),
    ("streak", "/striːk/", "n.", "条纹；性格特征",
     "He has a stubborn streak.",
     "他性格里有点固执。"),
    ("individualism", "/ˌɪndɪˈvɪdʒuəlɪzəm/", "n.", "个人主义",
     "American culture places great value on individualism.",
     "美国文化非常看重个人主义。"),
    ("hallway", "/ˈhɔːlweɪ/", "n.", "走廊；门厅",
     "She waited for me in the hallway.",
     "她在走廊里等我。"),
    ("conceptive", "/kənˈseptɪv/", "adj.", "概念的；构想的",
     "The conceptive stage comes before the design stage.",
     "概念阶段在设计阶段之前。"),
    ("perceptive", "/pəˈseptɪv/", "adj.", "有洞察力的；感知的",
     "She is a perceptive observer of human nature.",
     "她对人性的观察很有洞察力。"),
    ("tablespoon", "/ˈteɪblspuːn/", "n.", "大勺；汤匙",
     "Add two tablespoons of sugar.",
     "加两大勺糖。"),
    ("establishment", "/ɪˈstæblɪʃmənt/", "n.", "机构；建立",
     "It is a well-known educational establishment.",
     "这是一所知名的教育机构。"),
    ("organization", "/ˌɔːɡənaɪˈzeɪʃn/", "n.", "组织；机构",
     "She works for an international organization.",
     "她在一家国际组织工作。"),
    ("ware", "/weə(r)/", "n.", "货物；器皿",
     "The shop sells kitchen ware.",
     "这家店卖厨房用具。"),
    ("cooperation", "/kəʊˌɒpəˈreɪʃn/", "n.", "合作；协作",
     "Thank you for your cooperation.",
     "感谢您的合作。"),
    # ---- 第六批手写（连词那页）缺的实词 ----
    ("equally", "/ˈiːkwəli/", "adv.", "同样地；平等地",
     "The two plans are equally important.",
     "这两个方案同样重要。"),
    ("furthermore", "/ˌfɜːðəˈmɔː(r)/", "adv.", "此外；而且",
     "The house is too small; furthermore, it is too far away.",
     "这房子太小，而且离得太远。"),
    ("downright", "/ˈdaʊnraɪt/", "adv./adj.", "完全地；彻头彻尾的",
     "He was downright rude to the guests.",
     "他对客人粗鲁得彻头彻尾。"),
]


def main():
    if not os.path.exists(DB):
        print("找不到数据库：", DB)
        sys.exit(1)
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    added = skipped = 0
    for word, ph, pos, mean, ex, exzh in WORDS:
        row = conn.execute("SELECT id FROM words WHERE LOWER(word)=?", (word.lower(),)).fetchone()
        if row:
            skipped += 1
            print("  已有：%s (id=%s)" % (word, row["id"]))
            continue
        wid = conn.execute(
            "INSERT INTO words(word, phonetic, pos, meaning, example, example_zh,"
            " freq, source, level, theme) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (word, ph, pos, mean, ex, exzh, 0, "manual", "考研", "")).lastrowid
        conn.execute(
            "INSERT INTO word_senses(word_id, sense_no, pos, meaning, example, example_zh)"
            " VALUES (?,?,?,?,?,?)",
            (wid, 1, pos, mean, ex, exzh))
        added += 1
        print("  新增：%-16s id=%-5s %s" % (word, wid, mean))
    conn.commit()
    print("新增 %d 条 / 跳过 %d 条" % (added, skipped))
    conn.close()


if __name__ == "__main__":
    main()