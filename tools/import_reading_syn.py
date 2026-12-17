# -*- coding: utf-8 -*-
"""阅读同义替换入库：把两张手写笔记整理成 reading_synonyms 表。

一条记录 = 一个中文义项 + 一个英文说法 + 它在这个义项下的中文 + 备注。
组名就是中文义项（"坚持""巨大"这种），不设白名单——手抄的表随时会多一行。

第一版收 11 组 84 条，有 7 处手写存疑，第二版逐条定案：
  1. 「危急」不并入「坏」：坏是价值判断（good/bad），危急是严重程度（mild/severe），
     两条轴。阅读里 critical 替换的是「至关重要 / 决定性」，不是「坏」。组名改成
     「危急、严重」，并从 2 条补到 5 条（acute / grave / severe 都是这支队里的）。
     复查时又把 crucial 移了出去：crucial 是「extremely important」，走重要性轴，
     不表程度严重，硬放在这组里跟 acute / grave / severe 不是一回事；空出的位置
     换成 serious（a serious problem ＝ 严重的问题，这才是程度轴上的词），
     serious 另在「重要」组保留「重要的」义。
  2. merge 不归 emerge：merge 合并、emerge 出现，只是字形近，词义无关。
     merge 单开「合并」组（combine / consolidate / integrate / merger）。
  3. sound ＝ wise 单开「明智」组：sound judgement 的 sound 是「明智的、健全的」，
     跟「声音」无关，84 条里原本这一簇是空的。
  4. balance 不归「重视」：balance A against B 是「权衡」，单开「权衡」组。
  5. material / moment 留在「重要」，但把用法限死：material 只在 material evidence /
     material fact 里是「重要的」，moment 只在 of moment 里是，日常义都不是。
  6. suffer 不归「坚强」：suffer 是「遭受」，坚强是 strong / tough / harden，
     单开「遭受」组（bear / endure / sustain / undergo）。
  7. critical 重复不是错，是一词多义：「关键」组写「关键的」，「危急、严重」组写
     「危急的」，两处 zh 各自限定，不再一条里塞两个义项。

第二遍语义轴复查又动了三处（都属于「抄写时按中文义归错组」，不影响条数）：
  8. crucial / essential / vital 从「重视」挪到「重要」。这三个是形容词「至关重要的」
     「必不可少的」，而「重视」整组是动词（appreciate / value / treasure / attach
     importance to / pay attention to）。意义不同轴，词性也不同。
  9. essence 从「重视」挪到「中心」。essence 是名词「本质、精髓」，跟 heart / soul
     一样是「核心」义，本来就不是「重视」。
 10. serious 两边挂：在「重要」里是「重要的」，在「危急、严重」里是「严重的」，
     zh 各自限定，note 互相指向，跟 critical 同一个处理方式。

第三版（这一版）加了三张手写笔记的内容，并给每条引入「语气」：
  - tone 取值：褒 / 中 / 贬 / 连（连词），空表示还没定
  - 手写笔记里那一大摞「增多 / 巨大 / 提升 / 加速 / 神圣 / 得到 / 强调 / 优势 /
    前程」都是褒义词，按用户口径整批标「褒」
  - 唯一例外是 gloom：它跟 flourish / thrive / bloom 意思相反（暗淡、萧条），
    标「贬」，否则「前程」组里褒贬混在一起
  - 老的 15 组按语义补了 tone：遭遇类的「遭受」「危急、严重」是贬，其余多为褒或中

第四版加了贬义三页（缺点 / 困惑 / 阻碍 / 倒塌 / 轻微 / 劣势 / 拒绝 / 下降 /
延迟 / 暂停 / 紧张 / 批评 / 剧烈 / 垃圾 / 麻木 / 敌对 / 歧视），整批标「贬」。
严格说「轻微」「暂停」「下降」「麻木」偏中性，是"客观描述"不是"贬损"，但用户
明确说这三页都归贬义，先照着放；要拆随时拆。

第五版加了中性五页（雇佣 / 依赖 / 消息 / 植物 / 产量 / 最后 / 花费 / 吸引 /
义务 / 会议 / 诗词 / 时期 / 之前 / 揭露 / 揭示 / 处理 / 概念 / 精确 / 容忍 /
组成 / 构成 / 标准 / 预测 / 景 / 记录日记 / 紧、绷紧 / 紧张、紧迫 / 保持 /
保存 / 性格 / 特征 / 部署 / 普通 / 行为 / 走廊 / 清晰 / 领域 / 机会 / 抓紧 /
取消撤回 / 感知 / 环境 / 委员会 / 国会 / 容量 / 能力 / 机构 / 设备 / 货物 /
公司），整批标「中」。几个处理原则：
  - 中性页里的「困惑」五个词，贬义那批已经整组收过，这版跳过不重复开组
  - 「提升」页只有 promote 一个，它本来就在褒义「提升」组，只改备注
  - 「暂停」页只补了 hold / halt，原来的四个词留在贬义组（两边口径打架，待定）
  - 「紧」和「紧张」两块手写是分开的，因为贬义那边已经占了「紧张」这个名字，
    这里叫「紧、绷紧」「紧张、紧迫」，靠 zh 和备注互指
  - 手写是复数的（powers / strengths / criteria / surrounding）按单数或正确形式
    收，词库里本来就有 power / strength / criterion / surroundings

术语对照：第四版说的「第三批」= 贬义三页，第五版说的「第四批」= 中性五页。

第六版只有一页，页头手写了「中性（转折）关联」，但用户明确让归到「连词」这一档，
所以整批 tone='连'。这页表面是"关联词"，实际收的东西很杂——副词（moreover /
likewise / also）、数量短语（a host of / an ocean of）、情态动词（should / would）、
动词（conclude / settle）、形容词（thorough / radical），不是语法书意义上的连词。
按用户口径放在「连词」档里，组名照手写：此外 / 许多 / 不但…而且 / 可能 / 结果 /
结束 / 含义 / 彻底。
  - 「许多」全是短语，词库不收，点了复制原文
  - 「不但…而且」只收一条 not only ... but also，手写的 merely / just 变体写进备注
  - 「彻底」那组手写两个长得很像的词，thorough（彻底的）和 through（穿过），
    第二个语义对不上，照收但标存疑

注：第六批第二张图在归档前被微信临时目录清掉了，只录了第一张的 8 组。
  - 跨组的一词多义在这一版明显变多（fall / slide / decline / refuse / stick /
    acute / sharp / drastically / stress），全部靠 zh 互相区分 + note 互指，
    不做去重，否则「fall 既是倒塌又是下降」这种真多义会被吞掉一条。
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")

# (组名, 语气, [(英文, 这个义项下的中文, 备注), ...])
GROUPS = [
    ("坚持", "褒", [
        ("adhere", "坚持；粘附", "adhere to"),
        ("firm", "坚定的；牢固的", ""),
        ("hold", "坚持；保持", "hold on / hold to"),
        ("insist", "坚持（主张）", "insist on"),
        ("last", "持续；坚持", ""),
        ("maintain", "维持；坚持", ""),
        ("persist", "坚持；持续", "persist in"),
        ("preserve", "保持；保存", ""),
        ("soldier", "坚持（干下去）", "soldier on"),
        ("stick", "坚持；粘住", "stick to"),
        ("support", "支持", ""),
    ]),
    ("重视", "褒", [
        ("appreciate", "重视；欣赏", ""),
        ("attach", "附加；（attach importance to）认为有重要性", ""),
        ("attach importance to", "重视", "＝ pay attention to"),
        ("pay attention to", "注意；重视", ""),
        ("treasure", "珍视；珍宝", ""),
        ("value", "重视；珍视", ""),
    ]),
    ("重要", "褒", [
        ("account", "说明；账户", "手写归此，语义存疑"),
        ("big", "重大的", "a big problem 大问题"),
        ("central", "核心的；中心的", ""),
        ("chief", "主要的；首要的", ""),
        ("consequential", "重大的；随之发生的", ""),
        ("count", "重要；计数", "it counts 这很要紧"),
        ("crucial", "至关重要的；决定性的", "重要性轴，不表程度严重"),
        ("essential", "必不可少的；本质的", ""),
        ("fundamental", "根本的；基本的", ""),
        ("great", "重大的", "a great achievement"),
        ("headline", "头条；标题", "手写归此，语义存疑"),
        ("high", "高的；重大的", ""),
        ("honour", "荣誉；尊敬", "手写归此，语义存疑"),
        ("importance", "重要性", ""),
        ("major", "主要的；重要的", ""),
        ("material", "物质的；（material evidence）重要的", "只在 material evidence / material fact 里是「重要的」，日常义是「物质的」"),
        ("matter", "要紧；事情", "it matters 这很要紧"),
        ("mean", "意味着；有意义", "mean a lot to sb"),
        ("meaningful", "有意义的", ""),
        ("mission", "使命；任务", "手写归此，语义存疑"),
        ("moment", "时刻；（of moment）重要的", "只在 of moment 这种书面搭配里是「重要的」，a moment 是「时刻」"),
        ("prominent", "突出的；显著的", ""),
        ("responsible", "责任重大的", ""),
        ("scan", "扫描；浏览", "手写归此，语义存疑"),
        ("score", "得分；分数", "手写归此，语义存疑"),
        ("serious", "重要的", "「严重的」义见「危急、严重」组"),
        ("signal", "重大的；信号", "a signal victory 重大胜利"),
        ("significance", "重要性；意义", ""),
        ("significant", "重要的；显著的", ""),
        ("utmost", "极度的；最大的", "of the utmost importance"),
        ("vital", "至关重要的；生命攸关的", ""),
        ("weight", "分量；重要性", "carry weight 有分量"),
        ("worthwhile", "值得的", ""),
    ]),
    ("主要", "褒", [
        ("chief", "主要的；首席的", ""),
        ("core", "核心（的）", ""),
        ("dominant", "支配的；占优势的", ""),
        ("large", "大规模的", "to a large extent 在很大程度上"),
        ("leading", "领先的；主要的", ""),
        ("main", "主要的", ""),
        ("master", "主要的；精通", ""),
        ("primarily", "主要地", ""),
        ("prime", "首要的", ""),
        ("principal", "主要的；校长", ""),
    ]),
    ("收获", "褒", [
        ("acquire", "获得；学到", ""),
        ("attain", "达到；获得", ""),
        ("bonus", "奖金；额外收获", ""),
        ("buy", "购买；获得", "手写作 bought，buy 的过去式"),
        ("gain", "获得；增加", ""),
        ("harvest", "收获；收成", ""),
        ("obtain", "获得", ""),
        ("productive", "多产的；有成效的", ""),
        ("purchase", "购买", ""),
    ]),
    ("合适", "褒", [
        ("appropriate", "合适的", ""),
        ("become", "适合（衣着）", "That dress becomes you."),
        ("favourable", "有利的；认可的", ""),
        ("fit", "合适；合身", ""),
        ("right", "合适的；正确的", ""),
        ("suitable", "合适的", ""),
        ("tailor", "量身定做（合身）", "tailor to 针对…调整"),
    ]),
    ("关键", "褒", [
        ("critical", "关键的；至关重要的", "另有「危急的」「批评的」义，见「危急、严重」组"),
        ("driving force", "驱动力，推动力", ""),
        ("element", "要素，因素", ""),
        ("factor", "因素", ""),
        ("key", "关键（的）", ""),
        ("strategic", "战略（性）的", "战略上重要的"),
    ]),
    ("积极", "褒", [
        ("active", "积极的；活跃的", ""),
        ("aggressive", "积极进取的；好斗的", "褒贬看语境"),
        ("energetic", "精力充沛的", ""),
        ("motivate", "激励；驱动", ""),
        ("motive", "动机；目的", "名词，手写归此"),
        ("positive", "积极的；肯定的", ""),
        ("upside", "好处；积极的一面", ""),
    ]),
    ("坚强", "褒", [
        ("conviction", "信念；坚定", ""),
        ("force", "力量；强制", ""),
        ("harden", "使坚强；变硬", ""),
        ("strengthen", "加强", ""),
        ("strong", "坚强的；强壮的", ""),
        ("tough", "坚韧的；艰难的", ""),
    ]),
    ("合并", "中", [
        ("combine", "结合；合并", "combine A with B"),
        ("consolidate", "巩固；合并", ""),
        ("integrate", "整合；融入", "integrate into"),
        ("merge", "合并；融合", "merge with；原笔记误归「收获」"),
        ("merger", "（公司）合并", "名词；merger and acquisition 并购"),
    ]),
    ("中心", "褒", [
        ("center", "中心（美）", ""),
        ("centre", "中心（英）", ""),
        ("essence", "本质；精髓", "名词，别和 essential 混；the essence of…"),
        ("focus", "焦点；集中", ""),
        ("heart", "核心；心脏", ""),
        ("soul", "灵魂；核心", ""),
    ]),
    ("遭受", "贬", [
        ("bear", "承受；忍受", "bear the cost"),
        ("endure", "遭受；持续", "原笔记归「坚强」，实为「扛住」"),
        ("suffer", "遭受；受苦", "suffer from；原笔记误归「坚强」"),
        ("sustain", "承受；维持", "sustain losses"),
        ("undergo", "经历；接受", "undergo surgery"),
    ]),
    ("明智", "褒", [
        ("prudent", "审慎的；精明的", ""),
        ("rational", "理性的；合理的", ""),
        ("sensible", "明智的；合理的", ""),
        ("sound", "明智的；健全的", "sound judgement；另有「声音」「完好的」义"),
        ("wise", "明智的", ""),
    ]),
    ("危急、严重", "贬", [
        ("acute", "严重的；敏锐的", "acute shortage 严重短缺"),
        ("critical", "危急的；严重的", "另有「关键的」「批评的」义，见「关键」组"),
        ("grave", "严重的；严峻的", "grave concern 严重关切"),
        ("serious", "严重的", "另有「重要的」义，见「重要」组"),
        ("severe", "严重的；严厉的", ""),
    ]),
    ("权衡", "褒", [
        ("assess", "评估；权衡", ""),
        ("balance", "权衡；平衡", "balance A against B；strike a balance；原笔记误归「重视」"),
        ("trade-off", "权衡；取舍", "名词；a trade-off between A and B"),
        ("weigh", "权衡；称重", "weigh A against B"),
    ]),
    # ---------- 第三张手写笔记补的：增多这一大簇 ----------
    ("上升", "褒", [
        ("ascend", "上升；攀登", ""),
        ("climb", "攀升", ""),
        ("elevate", "升高", "另有「提升（地位）」义，见「提升」组"),
        ("go up", "上升", "短语"),
        ("hike", "上升；远足", "a price hike 涨价"),
        ("increase", "增加", ""),
        ("raise", "上升；举起", "另有「提高（水平）」义，见「提升」组"),
        ("rise", "上升；增长", ""),
        ("upward", "向上的", ""),
    ]),
    ("飙升", "褒", [
        ("explosion", "爆炸；激增", "an explosion in population"),
        ("rocket", "飞涨", "rocket 另有名词「火箭」义"),
        ("soar", "猛增；翱翔", ""),
        ("surge", "激增；涌动", ""),
    ]),
    ("显著", "褒", [
        ("considerably", "相当大地", "手写圈注，重点词"),
        ("dramatically", "急剧地；戏剧性地", ""),
        ("drastically", "大幅度地；激烈地", ""),
        ("markedly", "显著地", ""),
        ("remarkable", "显著的；非凡的", ""),
        ("sharp", "急剧的；敏锐的", ""),
        ("sharply", "急剧地；尖锐地", ""),
    ]),
    ("增加", "褒", [
        ("add", "增加；添加", ""),
        ("augment", "增加；扩大", "手写作 aggrand，应为 augment"),
        ("boost", "促进；提高", "另有「推动」义，见「加速」组"),
        ("contribute", "促成；贡献", "contribute to 导致"),
        ("expand", "扩大；扩张", ""),
        ("grow", "增长", ""),
        ("swell", "膨胀；增大", ""),
        ("widen", "加宽；扩大", "手写作 wide"),
    ]),
    ("巨大", "褒", [
        ("enormous", "巨大的", ""),
        ("giant", "巨大的；巨人", ""),
        ("great", "巨大的；伟大的", "另有「重大的」义，见「重要」组"),
        ("handsome", "可观的（数目）", "a handsome sum 一大笔钱"),
        ("huge", "巨大的", ""),
        ("large", "大的", ""),
        ("magnitude", "巨大；量级", "名词，order of magnitude 数量级"),
        ("tremendous", "巨大的；极好的", ""),
        ("vast", "广阔的；巨大的", ""),
    ]),
    ("提升", "褒", [
        ("advance", "推进；前进", ""),
        ("elevate", "提升（地位）", "另有「升高」义，见「上升」组"),
        ("enhance", "增强；提升", ""),
        ("improve", "改善；提高", ""),
        ("lift", "提升；举起", ""),
        ("mount", "增加；上升", ""),
        ("promote", "促进；提升", "手写注：提拔"),
        ("raise", "提高（水平）", "另有「上升」义，见「上升」组"),
        ("upgrade", "升级；提高", ""),
    ]),
    ("加速", "褒", [
        ("accelerate", "加速", ""),
        ("boost", "推动；加快", "另有「促进」义，见「增加」组"),
        ("burst", "爆发；猛冲", ""),
        ("dash", "猛冲", ""),
        ("expedite", "加快；促进", ""),
        ("hasten", "加快；催促", "＝ step up"),
        ("quick", "加快", "quicken 使加快"),
        ("race", "疾走；竞赛", ""),
        ("rush", "冲；急速", ""),
        ("speed", "加速", "speed up"),
        ("step up", "加快；加大", "短语"),
    ]),
    ("大量", "褒", [
        ("a great deal of", "大量的", "短语，接不可数"),
        ("well", "很；相当", "well 修饰程度，如 well over 远超"),
    ]),
    # ---------- 第四张手写笔记：神圣 / 得到 / 强调 / 优势 / 主导 / 前程 / 起作用 ----------
    ("神圣", "褒", [
        ("divine", "神圣的；神的", ""),
        ("heavenly", "天堂般的；极好的", ""),
        ("holy", "神圣的", ""),
        ("sacred", "神圣的", ""),
    ]),
    ("得到", "褒", [
        ("attain", "达到；实现", "另有「取得」义，见「收获」组"),
        ("collect", "收集；领取", ""),
        ("derive", "源于；获得", "derive from"),
        ("gain", "取得；赢得", "另有「获得；增加」义，见「收获」组"),
        ("obtain", "取得；弄到", "另有「获得」义，见「收获」组"),
        ("receipt", "收据；收到", "名词"),
        ("receive", "收到", ""),
        ("secure", "获得；确保", ""),
    ]),
    ("强调", "褒", [
        ("emphasis", "强调；重点", "名词，lay emphasis on"),
        ("highlight", "突出；强调", ""),
        ("impress", "使印象深刻", "impress on sb 使铭记"),
        ("stress", "强调；压力", ""),
        ("underline", "强调；下划线", ""),
    ]),
    ("优势", "褒", [
        ("advantage", "优势", ""),
        ("elegant", "优雅的", "手写归此，语义存疑"),
        ("grace", "优雅；风度", ""),
        ("merit", "优点；价值", ""),
        ("polish", "润色；优雅", ""),
        ("priority", "优先；优先权", "手写归此，语义存疑"),
        ("prize", "珍视；奖品", "手写归此，语义存疑"),
        ("quality", "品质；优点", ""),
        ("refine", "提炼；改进", "手写归此，实为「精炼」"),
        ("strength", "力量；长处", ""),
        ("superior", "更好的；上级的", ""),
    ]),
    ("主导", "褒", [
        ("ascendency", "优势；支配地位", ""),
        ("dominance", "主导；支配地位", "名词"),
        ("smooth", "顺利的", "手写归此，语义存疑"),
    ]),
    ("前程", "褒", [
        ("bloom", "繁盛；开花", ""),
        ("flourish", "繁荣；兴旺", ""),
        ("futurity", "未来；将来", "较少用"),
        ("promise", "前途；承诺", "a young man of promise"),
        ("prospect", "前景；前途", ""),
        ("thrive", "兴旺；茁壮成长", ""),
    ]),
    ("起作用", "褒", [
        ("have an effect on", "对…起作用", "短语"),
        ("play a role in", "在…中扮演角色；起作用", "短语"),
        ("take effect", "生效", "短语"),
        ("work for", "为…效力；起作用", "短语"),
    ]),
    # ---------- 第四批手写笔记：贬义那三页 ----------
    ("缺点", "贬", [
        ("defect", "缺点；缺陷", ""),
        ("deficiency", "缺乏；缺陷", "和 efficiency 对照着记"),
        ("disadvantage", "劣势；不利条件", ""),
        ("drawback", "缺点；弊端", "手写作 drawdraw"),
        ("evil", "邪恶；罪恶的", ""),
        ("faultless", "无缺点的；完美的", "反义：跟本组相反"),
        ("faulty", "有缺陷的；有错误的", ""),
        ("flaw", "瑕疵；缺陷", ""),
        ("shortcoming", "缺点；短处", ""),
        ("vice", "恶习；罪恶", ""),
        ("weakness", "弱点；虚弱", ""),
    ]),
    ("困惑", "贬", [
        ("blank", "空白的；（脑子）一片空白", ""),
        ("confuse", "使困惑；混淆", ""),
        ("dizzy", "头晕的；眩晕的", ""),
        ("embarrass", "使尴尬", ""),
        ("fog", "迷雾；使困惑", ""),
        ("perplex", "使困惑；难住", "手写圈注，重点词"),
        ("puzzle", "使困惑；谜", ""),
        ("swamp", "沼泽；使应接不暇", "swamp sb with 用…压垮"),
    ]),
    ("阻碍", "贬", [
        ("bar", "阻挡；栏杆", ""),
        ("barrier", "障碍；屏障", ""),
        ("block", "阻塞；阻挡", ""),
        ("brake", "刹车；抑制", ""),
        ("hinder", "阻碍；妨碍", ""),
        ("intervene", "干预；介入", "实为「干预」，手写归此"),
        ("jam", "堵塞；卡住", ""),
        ("obstacle", "障碍；阻碍", ""),
        ("obstruction", "阻塞；妨碍", "名词"),
    ]),
    ("倒塌", "贬", [
        ("collapse", "倒塌；崩溃", ""),
        ("come down", "倒塌；下降", "短语"),
        ("crash", "撞击；崩溃", ""),
        ("crumble", "崩塌；粉碎", ""),
        ("fall", "倒下；落下", "另有「下降」义，见「下降」组"),
        ("give way", "塌陷；让步", "短语"),
        ("slide", "（山体）滑落", "另有「下滑」义，见「下降」组"),
        ("tumble", "跌倒；暴跌", ""),
    ]),
    ("轻微", "贬", [
        ("faint", "微弱的；昏厥", ""),
        ("slight", "轻微的；少量的", ""),
    ]),
    ("劣势", "贬", [
        ("awful", "糟糕的；可怕的", ""),
        ("bad", "坏的；差的", ""),
        ("beast", "野兽；讨厌的人", "手写归此，语义存疑"),
        ("behind", "落后；在后面", "be behind 处于劣势"),
        ("defeat", "失败；打败", "手写归此"),
        ("harsh", "严厉的；恶劣的", ""),
        ("hazard", "危险；隐患", ""),
        ("inferiority", "劣势；次等", "名词；inferiority complex 自卑"),
        ("rotten", "腐烂的；糟糕的", ""),
    ]),
    ("拒绝", "贬", [
        ("black", "抵制；拒绝", "动词义，手写归此，存疑"),
        ("close", "关闭；合上", "手写注：关 / 闭合"),
        ("decline", "拒绝；婉拒", "另有「下降」义，见「下降」组"),
        ("deny", "否认；拒绝给予", ""),
        ("negative", "否定的；消极的", ""),
        ("pass", "不予理会；通过", "pass on 拒绝"),
        ("refuse", "拒绝", "另有名词「垃圾」义，见「垃圾」组"),
        ("reject", "拒绝；驳回", ""),
    ]),
    ("下降", "贬", [
        ("decrease", "减少；下降", ""),
        ("decline", "下降；衰退", "另有「拒绝」义，见「拒绝」组"),
        ("descend", "下降；下来", ""),
        ("diminish", "减少；降低", ""),
        ("dip", "下降；浸蘸", ""),
        ("dive", "暴跌；潜水", ""),
        ("downward", "向下的", ""),
        ("drop", "下降；掉落", ""),
        ("fall", "下降；下跌", "另有「倒塌」义，见「倒塌」组"),
        ("sink", "下沉；降低", ""),
        ("slide", "下滑；降低", "另有「（山体）滑落」义，见「倒塌」组"),
        ("slump", "暴跌；萧条", ""),
    ]),
    ("延迟", "贬", [
        ("defer", "推迟；延期", ""),
        ("delay", "延迟；耽搁", ""),
        ("detain", "扣留；耽搁", ""),
        ("postpone", "推迟；延期", ""),
        ("put off", "推迟", "短语"),
        ("reserve", "推迟；保留", "手写归此，语义存疑；另有「暂停」义，见「暂停」组"),
        ("suspend", "推迟；暂缓", "另有「暂停」义，见「暂停」组"),
    ]),
    ("暂停", "贬", [
        ("break", "中断；休息", ""),
        ("halt", "停止；暂停", "第五批手写补"),
        ("hold", "停住；握住", "hold on 稍等；第五批手写补"),
        ("pause", "暂停；停顿", ""),
        ("reserve", "预留；保留", "手写归此，语义存疑"),
        ("stop", "停止", ""),
        ("suspend", "暂停；中止", ""),
        ("suspension", "暂停；悬挂", "名词"),
    ]),
    ("紧张", "贬", [
        ("excite", "使兴奋；刺激", ""),
        ("fever", "发烧；狂热", "手写注：发烧"),
        ("intense", "强烈的；紧张的", ""),
        ("nervous", "紧张的；神经的", ""),
        ("strain", "拉紧；压力", ""),
        ("stress", "压力；紧张", "另有「强调」义，见「强调」组"),
        ("tension", "紧张；张力", "名词"),
        ("tight", "紧的；紧张的", ""),
    ]),
    ("批评", "贬", [
        ("blame", "责备；归咎", ""),
        ("comment", "评论；批评", ""),
        ("criticism", "批评；评论", "名词"),
        ("fault", "过错；缺点", ""),
        ("stick", "指责；挑刺", "手写归此，另有「坚持」义，见「坚持」组"),
    ]),
    ("剧烈", "贬", [
        ("acute", "剧烈的；急剧的", "另有「严重」义，见「危急、严重」组"),
        ("drastically", "猛烈地", "另有「大幅度地」义，见「显著」组"),
        ("explode", "爆炸；激增", ""),
        ("fierce", "猛烈的；激烈的", ""),
        ("intensity", "强度；剧烈", "名词"),
        ("sharp", "剧烈的；急剧的", "另有「显著」义，见「显著」组"),
        ("shock", "震惊；冲击", ""),
        ("terrible", "可怕的；糟糕的", ""),
        ("vigorous", "有力的；强烈的", "手写作 vigourous"),
        ("violent", "暴力的；猛烈的", ""),
    ]),
    ("垃圾", "贬", [
        ("dump", "倾倒；垃圾场", ""),
        ("garbage", "垃圾", ""),
        ("junk", "垃圾；废旧品", ""),
        ("litter", "垃圾；乱扔", ""),
        ("refuse", "垃圾；废弃物", "名词，另有「拒绝」义，见「拒绝」组"),
        ("rubbish", "垃圾；废话", ""),
        ("sweep", "清扫；扫过", ""),
        ("trash", "垃圾；废物", ""),
        ("waste", "废物；浪费", ""),
    ]),
    ("麻木", "贬", [
        ("asleep", "（肢体）发麻；睡着", "my foot is asleep 脚麻了"),
        ("numb", "麻木的；使麻木", ""),
        ("rigid", "僵硬的；死板的", ""),
        ("stiff", "僵硬的；生硬的", ""),
        ("stolidity", "迟钝；麻木", "名词，较少用"),
    ]),
    ("敌对", "贬", [
        ("competitor", "竞争者；对手", ""),
        ("enemy", "敌人", ""),
        ("opponent", "对手；反对者", ""),
        ("rival", "对手；竞争者", ""),
    ]),
    ("歧视", "贬", [
        ("belittle", "贬低；轻视", ""),
        ("contempt", "蔑视；轻蔑", "名词"),
        ("despise", "鄙视；蔑视", "手写注：鄙视"),
        ("despite", "尽管", "介词，手写归此，语义存疑"),
        ("discriminate", "歧视；区别", ""),
        ("look down upon", "看不起；蔑视", "短语"),
        ("mock", "嘲笑；模拟", "手写注：嘲笑"),
        ("neglect", "忽视；疏忽", ""),
        ("sexist", "性别歧视的；性别歧视者", ""),
    ]),
    # ---------- 第五批手写笔记：中性那五页 ----------
    # 注：这批的页头手写是「中性」，跟第四批「贬义」是同一本本子的连续几页。
    ("雇佣", "中", [
        ("employ", "雇佣；使用", ""),
        ("engage", "聘用；参与", ""),
        ("hire", "雇用；租用", ""),
    ]),
    ("依赖", "中", [
        ("attack", "攻击；着手", "手写归此，语义存疑"),
        ("depend on", "依赖；取决于", "短语"),
        ("rely on", "依靠；信赖", "短语"),
        ("rest", "依靠；休息", "rest on 取决于"),
    ]),
    ("消息", "中", [
        ("information", "信息", ""),
        ("latest", "最新消息；最新的", ""),
        ("message", "消息；短信", ""),
        ("news", "消息；新闻", ""),
        ("source", "来源", ""),
        ("tip", "提示；小费", ""),
        ("update", "更新；最新消息", ""),
        ("word", "消息；词", "word came that 有消息说"),
    ]),
    ("植物", "中", [
        ("corn", "玉米", ""),
        ("plant", "植物；种植", ""),
        ("root", "根；根源", ""),
        ("stem", "茎；stem from 源自", "手写注：茎、苗上"),
        ("vegetable", "蔬菜", ""),
    ]),
    ("产量", "中", [
        ("field", "田地；领域", "手写注：农田"),
        ("outcome", "成果；产出", ""),
        ("output", "产量；输出", "手写写了两次"),
        ("product", "产品；产物", ""),
        ("result", "结果；产出", ""),
        ("yield", "产量；屈服", ""),
    ]),
    ("最后", "中", [
        ("bottom", "底部；最末", "手写归此，语义存疑"),
        ("end", "结束；末端", ""),
        ("eventually", "最终", ""),
        ("finally", "最后；终于", ""),
        ("in the end", "最终", "短语"),
        ("last", "最后的；持续", ""),
        ("ultimate", "最终的；根本的", ""),
    ]),
    ("花费", "中", [
        ("charge", "收费；充电", "手写注：充电"),
        ("cost", "花费；成本", ""),
        ("expense", "开支；费用", ""),
        ("fare", "车费；票价", "手写注：车费"),
        ("fee", "费用；酬金", ""),
        ("rent", "租金；租用", ""),
        ("tuition", "学费；讲授", ""),
    ]),
    ("吸引", "中", [
        ("appeal to", "吸引；呼吁", "短语"),
        ("arrest", "逮捕；吸引（注意）", "arrest attention"),
        ("attract", "吸引", ""),
        ("charming", "迷人的", ""),
        ("draw", "吸引；画", "draw attention 引起注意"),
        ("engage", "吸引；参与", "另有「雇佣」义，见「雇佣」组"),
        ("grab", "抓住；吸引", ""),
        ("graceful", "优雅的", ""),
        ("interesting", "有趣的", ""),
        ("involve", "涉及；使参与", ""),
        ("magnetise", "吸引；磁化", ""),
        ("pull", "拉；吸引", ""),
    ]),
    ("义务", "中", [
        ("bound", "有义务的；必定", "be bound to"),
        ("commitment", "承诺；投入", "手写注：承诺"),
        ("duty", "义务；职责", ""),
        ("obligation", "义务；责任", ""),
        ("qualified", "合格的；有资格的", ""),
        ("responsible", "有责任的；负责的", ""),
        ("volunteer", "志愿者；自愿", ""),
    ]),
    ("会议", "中", [
        ("assembly", "集会；装配", ""),
        ("conference", "会议；大会", ""),
        ("convention", "大会；惯例", ""),
        ("council", "理事会；委员会", "另有「委员会」义，见「委员会」组"),
        ("cover", "涵盖；涉及", "手写归此，语义存疑"),
        ("meeting", "会议", "手写注：小型"),
        ("session", "会期；一场", "手写注：学年学期"),
        ("tradition", "传统；惯例", "手写归此，语义存疑"),
        ("UN", "联合国", "手写作 UNA，疑为 UN，缩写"),
    ]),
    ("诗词", "中", [
        ("composition", "作文；组成", "手写注：组成"),
        ("line", "诗行；线", ""),
        ("novel", "小说；新奇的", ""),
        ("poem", "诗", ""),
        ("production", "作品；生产", "手写注：作品"),
        ("rhyme", "押韵；韵脚", ""),
        ("verse", "诗句；韵文", ""),
        ("words", "文字；歌词", ""),
        ("work", "作品；工作", ""),
    ]),
    ("时期", "中", [
        ("chapter", "章节；时期", ""),
        ("day", "日子；时代", ""),
        ("era", "时代；纪元", ""),
        ("honeymoon", "蜜月", ""),
        ("period", "时期；周期", ""),
        ("season", "季节；赛季", ""),
        ("session", "会期；学期", "另有「会议」义，见「会议」组"),
        ("stage", "阶段；舞台", ""),
        ("time", "时间；时期", ""),
    ]),
    ("之前", "中", [
        ("ahead", "在前；提前", "ahead of"),
        ("before", "之前", ""),
        ("precedent", "先例；在前的", ""),
        ("previous", "先前的；以前的", ""),
    ]),
    ("揭露", "中", [
        ("disclose", "披露；揭开", ""),
        ("discover", "发现", ""),
        ("display", "展示；陈列", ""),
        ("expose", "揭露；使暴露", ""),
        ("exposure", "暴露；曝光", "名词"),
        ("indicate", "表明；指示", "另有「揭示」义，见「揭示」组"),
        ("record", "记录；录制", ""),
        ("reflect", "反映；反射", ""),
        ("register", "登记；注册", ""),
        ("reveal", "揭示；显露", ""),
        ("show", "展示；表明", ""),
        ("uncover", "揭开；揭露", ""),
    ]),
    ("揭示", "中", [
        ("declare", "宣布；申报", ""),
        ("direct", "指引；直接的", ""),
        ("guide", "指导；引导", ""),
        ("imply", "暗示；意味着", ""),
        ("indicate", "表明；指出", "另有「揭露」义，见「揭露」组"),
        ("instruction", "指示；说明", "名词"),
        ("point", "指向；要点", "point to"),
        ("sign", "迹象；签名", ""),
        ("stamp", "印章；跺脚", ""),
    ]),
    ("处理", "中", [
        ("accomplish", "完成；实现", ""),
        ("achieve", "实现；达到", ""),
        ("address", "处理；地址；演讲", "address the issue"),
        ("attend", "出席；处理", "attend to"),
        ("complete", "完成；完整的", ""),
        ("conduct", "进行；行为", "另有「行为」义，见「行为」组"),
        ("deal with", "处理；应付", "短语"),
        ("dispose", "处理；处置", "dispose of"),
        ("finish", "完成；做完", ""),
        ("handle", "处理；把手", ""),
        ("manage", "处理；管理", ""),
        ("treatment", "处理；治疗", "名词"),
        ("work", "工作；处理", "work out 解决"),
    ]),
    ("概念", "中", [
        ("abstract", "摘要；抽象的", "手写注：抽象的"),
        ("conceive", "构想；设想", "手写注：构想"),
        ("concept", "概念", ""),
        ("construct", "构想；建造", "另有「组成」义，见「组成」组"),
        ("idea", "想法；主意", ""),
        ("notion", "概念；观念", "手写圈注"),
    ]),
    ("精确", "中", [
        ("accurate", "准确的", ""),
        ("exact", "精确的；确切", ""),
        ("nice", "好的；精细的", "a nice distinction 细微区别"),
        ("perfect", "完美的", ""),
        ("precise", "精确的", ""),
        ("rigor", "严格；严谨", "名词"),
        ("strict", "严格的", "另有「紧张」义，见「紧张、紧迫」组"),
        ("surgical", "外科的；精准的", "手写注：外科"),
    ]),
    ("容忍", "中", [
        ("accept", "接受；认可", ""),
        ("endure", "忍受；持续", "另有「遭受」义，见「遭受」组"),
        ("impatient", "不耐烦的", "反义：跟本组相反"),
        ("put up with", "忍受", "短语"),
        ("stick", "容忍；忍受", "can't stick it；另有「坚持」义，见「坚持」组"),
        ("tolerate", "容忍；忍受", ""),
    ]),
    ("组成", "中", [
        ("component", "组成部分；部件", "名词"),
        ("compose", "组成；创作", "be composed of"),
        ("comprise", "包含；构成", ""),
        ("constitute", "构成；组成", ""),
        ("constitution", "构成；宪法", "名词"),
        ("consist", "组成；在于", "consist of"),
        ("construct", "构建；建造", "另有「概念」义，见「概念」组"),
        ("fabrication", "制造；捏造", "名词"),
        ("form", "组成；形式", ""),
        ("make up", "组成；编造", "短语"),
    ]),
    ("构成", "中", [
        ("comprehend", "理解；包含", "手写注：理解"),
        ("underlie", "构成基础；位于…之下", ""),
        ("understand", "理解；懂", ""),
    ]),
    ("标准", "中", [
        ("criterion", "标准；准则", "手写作 criteria，按单数收"),
        ("index", "指数；索引", "手写注：指数"),
        ("level", "水平；层次", ""),
        ("mark", "标记；分数", ""),
        ("measure", "衡量；措施", ""),
        ("norm", "规范；常态", ""),
        ("standard", "标准；规格", ""),
    ]),
    ("预测", "中", [
        ("anticipate", "预料；期望", "手写注：期望"),
        ("estimate", "估计", ""),
        ("forecast", "预报；预测", "手写注：预报"),
        ("foresee", "预见", "手写注：预见"),
        ("perception", "认知；知觉", "手写注：知觉"),
        ("predict", "预测", "手写注：预测"),
        ("projection", "预测；投影", "手写注：投影"),
    ]),
    ("景", "中", [
        ("circumstance", "环境；情况", ""),
        ("prospect", "前景；可能性", "手写注：前景"),
        ("scene", "景象；现场", ""),
        ("scenery", "风景；景色", "手写注：风景"),
        ("sight", "景象；视力", ""),
        ("spectacle", "景象；奇观", "手写注：奇观"),
    ]),
    ("记录日记", "中", [
        ("blog", "博客", ""),
        ("column", "专栏；柱", "手写注：专栏"),
        ("diary", "日记", ""),
        ("journal", "日志；期刊", ""),
        ("log", "日志；记录", ""),
        ("magazine", "杂志", ""),
        ("newspaper", "报纸", ""),
        ("routine", "常规；日常", "另有「普通」义，见「普通」组"),
        ("schedule", "日程；安排", "手写注：日程表"),
    ]),
    ("紧、绷紧", "中", [
        ("strain", "拉紧；扭伤", "另有「压力」义，见「紧张」组"),
        ("stretch", "伸展；拉长", ""),
        ("tight", "紧的；密封的", "另有「紧张」义，见「紧张」组"),
        ("tension", "张力；拉力", "另有「紧张」义，见「紧张」组"),
    ]),
    ("紧张、紧迫", "中", [
        ("against", "反对；靠着", ""),
        ("bind", "捆绑；约束", ""),
        ("impact", "影响；冲击", ""),
        ("matter", "事情；要紧", "it matters 要紧"),
        ("nervous", "紧张不安的", "另有「神经的」义，见「紧张」组"),
        ("strict", "严格的；紧迫的", "另有「精确」义，见「精确」组"),
        ("urgent", "紧急的；急迫的", ""),
    ]),
    ("保持", "中", [
        ("balance", "平衡；余额", "另有「权衡」义，见「权衡」组"),
        ("conservation", "保护；保存", "名词"),
        ("hold", "保持；握住", "另有「暂停」义，见「暂停」组"),
        ("keep", "保持；保存", ""),
        ("maintain", "保持；维持", ""),
        ("remain", "保持；剩余", ""),
        ("stabilize", "使稳定", ""),
        ("stay", "停留；保持", ""),
        ("stick", "粘住；附着", "另有「批评」义，见「批评」组"),
        ("sustain", "维持；支撑", ""),
    ]),
    ("保存", "中", [
        ("conserve", "保存；节约", ""),
        ("preserve", "保存；保护", ""),
        ("reserve", "保留；预订", "另有「暂停」义，见「暂停」组"),
        ("retain", "保留；保持", ""),
        ("save", "保存；拯救", ""),
        ("store", "储存；商店", ""),
    ]),
    ("性格", "中", [
        ("character", "性格；角色", ""),
        ("disposition", "性情；部署", "另有「部署」义，见「部署」组"),
        ("nature", "本性；自然", ""),
        ("personality", "性格；个性", ""),
        ("streak", "性格特征；条纹", "手写注：癖性"),
        ("temperament", "气质；性情", "手写注：气质"),
    ]),
    ("特征", "中", [
        ("attribute", "属性；归因于", ""),
        ("distinction", "区别；卓越", ""),
        ("feature", "特征；特色", ""),
        ("genius", "天才；天赋", ""),
        ("identity", "身份；特征", ""),
        ("individualism", "个人主义", ""),
        ("trait", "特征；特性", "手写注：特性"),
    ]),
    ("部署", "中", [
        ("deploy", "部署；调配", ""),
        ("disposition", "部署；性情", "另有「性格」义，见「性格」组"),
        ("strategy", "战略；策略", ""),
    ]),
    ("普通", "中", [
        ("average", "平均的；普通的", "手写圈注"),
        ("common", "普通的；共同的", ""),
        ("general", "一般的；总的", "手写圈注"),
        ("ordinary", "普通的；平常的", ""),
        ("regular", "常规的；定期的", ""),
        ("routine", "常规的；日常", "另有「记录日记」义，见「记录日记」组"),
        ("simple", "简单的；朴素的", ""),
        ("standard", "标准的；标准", "另有「标准」义，见「标准」组"),
    ]),
    ("行为", "中", [
        ("act", "行为；行动", ""),
        ("behave", "举止；表现", ""),
        ("conduct", "行为；进行", "另有「处理」义，见「处理」组"),
        ("deed", "行为；事迹", ""),
    ]),
    ("走廊", "中", [
        ("corridor", "走廊；过道", ""),
        ("gallery", "画廊；走廊", "手写注：画廊"),
        ("hall", "门厅；大厅", "手写注：门厅"),
        ("hallway", "走廊；门厅", ""),
        ("passage", "通道；章节", "手写注：章节"),
        ("porch", "门廊", "手写注：门廊"),
    ]),
    ("清晰", "中", [
        ("clarify", "阐明；澄清", "手写注：阐明"),
        ("clear", "清楚的；清除", "手写注：清楚"),
        ("neat", "整洁的", "手写注：整齐"),
        ("pure", "纯净的；纯粹的", "手写注：纯净"),
        ("simplify", "简化", "手写注：简化"),
        ("wipe", "擦拭；消除", "手写注：消除"),
    ]),
    ("领域", "中", [
        ("area", "领域；区域", "手写注：区域"),
        ("domain", "领域；范围", ""),
        ("field", "领域；田地", "另有「产量」义，见「产量」组"),
        ("kingdom", "王国；领域", ""),
        ("province", "省；领域", ""),
        ("realm", "领域；王国", ""),
        ("region", "地区；区域", ""),
    ]),
    ("机会", "中", [
        ("accident", "意外；事故", "by accident 偶然"),
        ("casual", "偶然的；随意的", "手写注：偶然"),
        ("chance", "机会；偶然", ""),
        ("fortune", "运气；财富", ""),
        ("occasion", "场合；机会", "手写注：场合"),
        ("opportunity", "机会", ""),
        ("probability", "可能性；概率", ""),
    ]),
    ("抓紧", "中", [
        ("arrest", "逮捕；抓住", "另有「吸引」义，见「吸引」组"),
        ("capture", "捕获；夺取", ""),
        ("catch", "抓住；赶上", ""),
        ("claw", "抓；爪", "手写注：爪"),
        ("cling", "紧抓；依附", "cling to"),
        ("grasp", "抓住；理解", ""),
        ("grip", "紧握；掌控", ""),
        ("hold", "握住；保持", "另有「保持」义，见「保持」组"),
        ("improve", "改进；提高", "手写归此，语义存疑"),
        ("nail", "钉子；抓住", "nail down 确定"),
        ("paw", "爪子；抓", "手写注：爪子"),
        ("scratch", "抓；挠", "手写注：挠"),
        ("seize", "抓住；夺取", ""),
        ("snatch", "抢夺；一把抓住", ""),
    ]),
    ("取消撤回", "中", [
        ("call off", "取消", "短语"),
        ("cancel", "取消；废除", ""),
        ("recall", "召回；回忆", ""),
        ("remove", "移除；去掉", ""),
        ("withdraw", "撤回；取款", ""),
    ]),
    ("感知", "中", [
        ("cognitive", "认知的", "手写注：认知"),
        ("conceptive", "概念的", ""),
        ("greet", "问候；打招呼", "手写注：问候打招呼；归此存疑"),
        ("perceive", "察觉；理解", "手写注：感觉"),
        ("perceptive", "有洞察力的；感知的", "手写注：看法"),
    ]),
    ("环境", "中", [
        ("circumstance", "情形；境况", "另有「景」义，见「景」组"),
        ("environment", "环境", ""),
        ("landscape", "景观；风景", ""),
        ("setting", "环境；设置", ""),
        ("surroundings", "环境；周围", "手写作 surrounding"),
    ]),
    ("委员会", "中", [
        ("board", "董事会；木板", ""),
        ("commission", "委员会；佣金", ""),
        ("committee", "委员会", ""),
        ("corporation", "法人团体；公司", "另有「公司」义，见「公司」组"),
        ("council", "委员会；理事会", "另有「会议」义，见「会议」组"),
        ("executive", "主管；行政的", ""),
        ("jury", "陪审团；评审团", "手写注：陪审团"),
    ]),
    ("国会", "中", [
        ("congress", "国会；代表大会", ""),
    ]),
    ("容量", "中", [
        ("bowl", "碗；碗状物", "手写注：碗"),
        ("capacity", "容量；能力", "另有「能力」义，见「能力」组"),
        ("content", "内容；含量", "手写注：内容"),
        ("litre", "升", "手写注：一升"),
        ("tablespoon", "大勺；汤匙", "手写注：大勺"),
        ("volume", "容量；音量", "手写注：容量、音量、体积"),
    ]),
    ("能力", "中", [
        ("ability", "能力", ""),
        ("capacity", "能力；容量", "另有「容量」义，见「容量」组"),
        ("knowledge", "知识", ""),
        ("power", "能力；权力", "手写作 powers"),
        ("skills", "技能；技巧", ""),
        ("speech", "演讲；言语", ""),
        ("strength", "长处；力量", "手写作 strengths"),
    ]),
    ("机构", "中", [
        ("agency", "机构；代理处", "另有「公司」义，见「公司」组"),
        ("establishment", "机构；建立", ""),
        ("house", "房子；议院", "the House 议院"),
        ("institution", "机构；制度", ""),
        ("intelligence", "情报；智力", "手写注：情报机构"),
        ("organization", "组织；机构", ""),
    ]),
    ("设备", "中", [
        ("device", "装置；设备", ""),
        ("equipment", "设备；装备", ""),
        ("facility", "设施；便利", ""),
        ("instrument", "仪器；乐器", "手写注：代指乐器"),
        ("intellectual equipment", "知识装备；智力储备", "短语；手写注：知识储备"),
        ("plant", "工厂；植物", "另有「植物」义，见「植物」组"),
    ]),
    ("货物", "中", [
        ("commodity", "商品；货物", ""),
        ("freight", "货物；运费", ""),
        ("goods", "货物；商品", ""),
        ("ware", "货物；器皿", "ware(s)"),
    ]),
    ("公司", "中", [
        ("agency", "代理公司；机构", "另有「机构」义，见「机构」组"),
        ("business", "公司；生意", ""),
        ("carrier", "运输公司；承运人", "手写注：运输公司"),
        ("company", "公司", ""),
        ("cooperation", "合作；合作社", "手写注：合作"),
        ("corporation", "公司；法人", "手写注：大型公司"),
        ("enterprise", "企业；事业", "手写圈注"),
        ("firm", "公司；坚固的", ""),
        ("office", "办公室；职务", ""),
        ("operation", "经营；手术", ""),
    ]),
    # ---------- 第六批手写笔记：连词那页 ----------
    # 页头手写「中性（转折）关联」，用户归到「连词」这一档，整批标「连」。
    ("此外", "连", [
        ("again", "再次；而且", ""),
        ("also", "也；而且", ""),
        ("beside", "此外；在…旁边", "手写注：此外"),
        ("equally", "同样地；同等地", ""),
        ("furthermore", "再者；此外", "手写注：再者"),
        ("in addition", "另外；此外", "短语"),
        ("in addition to", "除…之外（还）", "短语"),
        ("likewise", "同样；也", ""),
        ("moreover", "而且；此外", "手写注：而且，写了两遍"),
    ]),
    ("许多", "连", [
        ("a bunch of", "一束；一捆；一群", "短语，手写注：一束/捆/串，一群"),
        ("a crop of", "一批；大量", "短语"),
        ("a host of", "许多；一大批", "短语"),
        ("a number of", "许多；若干", "短语"),
        ("a world of", "无数的；大量的", "短语"),
        ("an array of", "一系列；大量", "短语"),
        ("an ocean of", "大量的；无穷的", "短语"),
        ("lots of", "许多", "短语"),
    ]),
    ("不但…而且", "连", [
        ("not only ... but also", "不但…而且", "手写作 not only / merely / just ... but"),
    ]),
    ("可能", "连", [
        ("allow", "允许；使成为可能", ""),
        ("likely", "可能的；很可能", ""),
        ("maybe", "也许；可能", ""),
        ("permit", "允许；许可", ""),
        ("possible", "可能的", ""),
        ("promise", "承诺；有望", "promise to be 有望成为"),
        ("should", "应该；可能", ""),
        ("would", "将会；可能", ""),
    ]),
    ("结果", "连", [
        ("consequence", "后果；结果", ""),
        ("effect", "效果；影响", ""),
        ("ending", "结局；结尾", "名词"),
        ("follow", "跟随；随之而来", "it follows that 由此可见"),
        ("fruit", "果实；成果", "手写注：果实"),
        ("harvest", "收成；成果", ""),
        ("outcome", "结果；成果", "另有「产量」义，见「产量」组"),
        ("resolution", "决议；解决", ""),
        ("result", "结果；导致", "另有「产量」义，见「产量」组"),
    ]),
    ("结束", "连", [
        ("close", "结束；关闭", "另有「拒绝」义，见「拒绝」组"),
        ("complete", "完成；结束", "另有「处理」义，见「处理」组"),
        ("conclude", "结束；得出结论", ""),
        ("finish", "结束；完成", "另有「处理」义，见「处理」组"),
        ("over", "结束；在上方", "all over 结束；手写圈注"),
        ("pass", "结束；通过", "另有「拒绝」义，见「拒绝」组"),
        ("settle", "解决；安顿", "手写注：解决"),
        ("terminate", "终止；结束", ""),
    ]),
    ("含义", "连", [
        ("define", "定义；界定", ""),
        ("implication", "含义；暗示", ""),
        ("import", "含义；进口", "名词"),
        ("meaning", "意思；含义", ""),
        ("point", "意义；要点", "另有「指向」义，见「揭示」组"),
        ("purpose", "目的；意图", ""),
        ("relevant", "相关的；切题的", ""),
        ("sense", "意义；感觉", ""),
        ("significance", "意义；重要性", ""),
    ]),
    ("彻底", "连", [
        ("downright", "完全的；彻头彻尾的", ""),
        ("radical", "根本的；激进的", ""),
        ("thorough", "彻底的；详尽的", "手写第一个词，少一个 o 就是 through"),
        ("through", "穿过；通过", "手写第二个词，语义存疑"),
    ]),
    # ---- 手写笔记「中性」页补充（第二张图）----
    ("普遍", "中", [
        ("general", "普遍的；一般的", "另有「一般的」义，见「普通」组"),
        ("popular", "流行的；受欢迎的", ""),
        ("prevail", "盛行；流行", "动词，it prevails 很普遍"),
        ("prevalent", "流行的；普遍的", ""),
        ("universal", "普遍的；通用的", ""),
        ("widespread", "广泛的；普遍的", ""),
    ]),
    ("不得不", "中", [
        ("be obliged to", "不得不；有义务", "短语"),
        ("cannot but", "不得不；只能", "短语，cannot but do"),
        ("have to", "不得不；必须", "短语"),
        ("must", "必须；一定", ""),
    ]),
    ("几乎不", "中", [
        ("barely", "几乎不；仅仅", ""),
        ("hardly", "几乎不", ""),
        ("rarely", "很少；难得", ""),
        ("scarcely", "几乎不；简直不", ""),
        ("seldom", "很少；不常", ""),
    ]),
    ("认为", "中", [
        ("comprehend", "理解；领会", "另有「构成」组，手写注：理解"),
        ("concept", "概念", "名词，另有「概念」组"),
        ("count", "认为；算作", "count sb as A 认为某人是 A；另有「重要」义，见「重要」组"),
        ("follow", "理解；听懂", "I don't follow 我没听懂；另有「结果」义，见「结果」组"),
        ("grasp", "理解；抓住", "另有「抓紧」组"),
        ("grip", "理解；紧握", "另有「抓紧」组"),
        ("handle", "应对；处理", "另有「处理」组"),
        ("identify", "认定；辨认", "identify A as B 认定 A 是 B"),
        ("notion", "概念；观念", "名词，另有「概念」组"),
        ("perceive", "认为；察觉", "perceive A as B；另有「感知」组"),
        ("regard", "认为；看待", "regard A as B"),
        ("treat", "看待；对待", "treat A as B"),
        ("understand", "理解；懂", "另有「构成」组"),
        ("view", "看待；观点", "view A as B"),
    ]),
]

# gloom 单独标贬：它跟 flourish / thrive / bloom 意思相反，混在「前程」里会把褒贬搅乱
EXTRA = [
    ("前程", "贬", [("gloom", "暗淡；忧郁", "反义，跟 flourish / thrive 相反")]),
]


def ensure_schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS reading_synonyms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cat TEXT NOT NULL, term TEXT NOT NULL,
        zh TEXT DEFAULT '', note TEXT DEFAULT '',
        word_id INTEGER REFERENCES words(id) ON DELETE SET NULL,
        created_at TEXT DEFAULT (datetime('now','localtime')))""")
    conn.execute("CREATE INDEX IF NOT EXISTS ix_rs_cat ON reading_synonyms(cat)")
    cols = [r[1] for r in conn.execute("PRAGMA table_info(reading_synonyms)")]
    if "tone" not in cols:
        conn.execute("ALTER TABLE reading_synonyms ADD COLUMN tone TEXT DEFAULT ''")
        print("已加 tone 列")


def main():
    if not os.path.exists(DB):
        print("找不到数据库：", DB)
        sys.exit(1)
    conn = sqlite3.connect(DB)
    ensure_schema(conn)

    vocab = {r[0].lower(): r[1] for r in conn.execute("SELECT word, id FROM words")}
    conn.execute("DELETE FROM reading_synonyms")
    n = hit = 0
    for cat, tone, items in GROUPS + EXTRA:
        for term, zh, note in items:
            wid = vocab.get(term.lower())
            conn.execute(
                "INSERT INTO reading_synonyms(cat, term, zh, note, tone, word_id)"
                " VALUES (?,?,?,?,?,?)",
                (cat, term, zh, note, tone, wid))
            n += 1
            if wid:
                hit += 1
    conn.commit()

    total = conn.execute("SELECT COUNT(*) FROM reading_synonyms").fetchone()[0]
    cats = conn.execute("SELECT COUNT(DISTINCT cat) FROM reading_synonyms").fetchone()[0]
    print("写入 %d 条 / %d 组（其中 %d 条能对上词库里的词）" % (total, cats, hit))
    for cat, tone, c in conn.execute(
            "SELECT cat, tone, COUNT(*) FROM reading_synonyms GROUP BY cat ORDER BY cat"):
        print("  %-10s %s  %d" % (cat, tone, c))
    print()
    for tone, c in conn.execute(
            "SELECT tone, COUNT(*) FROM reading_synonyms GROUP BY tone"):
        print("  语气 %-3s %d 条" % (tone or "(空)", c))
    conn.close()


if __name__ == "__main__":
    main()