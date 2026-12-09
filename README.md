# 英语单词学习系统 WordNest（全栈版 · 求职项目）

Flask + SQLite 的英语单词学习系统：后端 32 个路由（27 个 REST 接口 + 5 个页面/登录路由），前端是原生 JS 单页应用（12 个视图 + 详情抽屉 + 编辑弹窗 + 极坐标词群图），所有列表、统计、增删改都真实落库，没有一处假数据。

- 演示账号：`26101720725` / `26101720725`（王一然，佳木斯大学 计算机科学与技术）
- 其它演示账号：`wangyiran`、`wangrui`、`tianyuan`、`liwenjing`、`sunhaiming`、`zhaoyinuo`，密码均为 `123456`
- 登录页有「一键进入演示账号」按钮，求职演示不用敲密码

## 技术栈（全部沿用项目原有技术，未引入新框架）

| 层 | 技术 |
| --- | --- |
| 后端 | Python 3.13 + Flask 3.1（路由 / session / Jinja2 模板） |
| 数据库 | SQLite 3（`sqlite3` 标准库直连，WAL 模式，外键 + 21 个索引） |
| 认证 | Werkzeug 密码哈希 + Flask session（7 天有效期） |
| 前端 | 原生 JS（fetch + hash 路由 + 手写 SVG）+ 原生 CSS 变量，零第三方库 |
| 运行 | 单进程 `run_server.py`，双击 `start.bat` 一键启动 |

## 数据库设计（13 张表，主外键串起来）

| 表 | 规模 | 说明 | 关联 |
| --- | --- | --- | --- |
| `words` | 5,700 | 单词主表（拼写/音标/词性/释义/难度/真题频次/**话题大类**） | 被下面 8 张表引用 |
| `word_senses` | 5,796 | 一词多义：词性 + 释义 + 例句 + 例句翻译 | `word_id → words.id` 级联删除 |
| `word_synonyms` | 9,341 | 一义多词：按 `sense_id` 挂在具体义项上，覆盖 3,516 个词；`kind` 分严格同义 / 阅读替换 / 同类词 | `word_id → words.id`、`sense_id → word_senses.id` |
| `word_collocations` | 91 | 常见搭配：短语 + 释义 + 例句 | `word_id → words.id` |
| `affixes` | 139 | 前缀 / 词根 / 后缀，含含义与例词 | — |
| `word_affixes` | 3,737 | 词—词缀关联（预计算，覆盖 2,676 词） | `word_id`、`affix_id` 双向索引 |
| `similar_groups` | 1,064 | 形近词组（长得像、易混），带 `reason` 标注来源 | — |
| `similar_words` | 2,515 | 形近组成员，`group_id` / `word_id` 全非空 | `group_id → similar_groups.id`、`word_id → words.id` |
| `articles` / `article_words` | 2 / 23 | 阅读文章与可点词 | 正文 `[[word]]` 标记 → `word_id` |
| `users` | 7 | 用户 + 昵称 | — |
| `user_words` | 94 | 单词本：`learning` / `mastered` / 收藏 | `user_id`、`word_id` 唯一索引 |
| `study_logs` | 1,315 | 学习流水（认识/模糊/不认识 + 日期） | `user_id`、`word_id`、`day` 索引 |
| `quiz_records` | 174 | 训练答题记录 | `user_id`、`word_id` 索引 |
| `word_defs` | 5,298 | 朗文英英释义缓存 | `word_id` |

关联链路：`words` 为中心，向下挂义项 → 义项挂近义词 → 词挂搭配 / 词缀 / 形近组 / 阅读标注；向上通过 `user_words`、`study_logs`、`quiz_records` 挂到 `users`，一个词能同时查到"它有哪些义项、每个义项的近义、哪些用户学过、在哪些文章里出现"。

## 性能：把 7 秒的首屏改成 39 毫秒

原始版本 `/api/words` 一次性把 5,657 个单词连同全部子表塞给浏览器，`_word_dict()` 对每个词查 3 次子表，约 1.7 万次 SQL（典型 N+1）：

| 接口 | 改造前 | 改造后 |
| --- | --- | --- |
| `GET /api/words` | 7,181 ms / 5.94 MB | ≈20 ms / 3.9 KB（`?page=1&size=20` 分页） |
| `GET /api/overview` | — | ≈28 ms / 2.5 KB（只回统计，不回明细） |
| 单词详情 | 混在大包中 | ≈23 ms / 4.3 KB，按需拉取 |

具体做法：

1. **列表分页 + 详情按需**：列表只回 `id/word/phonetic/pos/meaning/freq`，点开某词才请求 `/api/word/<id>` 拿义项、近义、搭配、词缀、英译。
2. **消灭 N+1**：所有子表查询改成 `WHERE word_id IN (...)` 批量取回，在 Python 里按 `word_id` 分组拼装，SQL 次数从 O(n) 降到 O(1)。
3. **预计算关联**：词—词缀关系由 `build_affix_links.py` 离线算好写进 `word_affixes`，查询不再现场做字符串匹配。
4. **索引 + WAL**：`words.word`、`word_senses.word_id`、`word_affixes.affix_id`、`study_logs(user_id, day)` 等 21 个索引；`journal_mode=WAL`、`synchronous=NORMAL`，读写不互相阻塞。
5. **前端只拉需要的**：切页才请求下一页，搜索走 `/api/search`（`LIMIT 20`），词群图只取骨架节点。

## 接口一览（27 个 REST）

| 分类 | 接口 |
| --- | --- |
| 概览 | `GET /api/overview`（词数/义项/词缀/关联/今日/连续天数/正确率/A-Z 分布） |
| 词库 | `GET /api/words`（分页、按字母、按频次、搜索，`size` 上限 600）、`GET /api/search`、`GET /api/word/<id>`、`GET /api/letters`（A-Z 各首字母词数，给索引条用） |
| 词条维护 | `POST /api/word`、`PUT /api/word/<id>`、`DELETE /api/word/<id>`（级联删义项/近义/搭配/关联） |
| 义项 / 近义 | `PUT /api/sense/<id>`、`POST /api/synonym`、`DELETE /api/synonym/<id>` |
| 词根词缀 | `GET /api/affixes`、`GET /api/affix/<id>` |
| 形近 / 词群 | `GET /api/similar`、`GET /api/similar_groups`、`GET /api/graph` |
| 话题网络 | `GET /api/themes`（九大话题 + 词数）、`GET /api/theme/<name>`（某话题全部词，按频次排） |
| 单词本 | `GET /api/book`、`POST /api/book`（添加/移除） |
| 学习 | `GET /api/study`（学习队列）、`POST /api/study/log`（认识/模糊/不认识） |
| 训练 | `GET /api/quiz`（四选一，干扰项同词性）、`POST /api/quiz/log` |
| 阅读 / 词典 | `GET /api/article/<id>`、`GET /api/def/<word>`（朗文英英释义，带本地缓存） |
| 社交 | `GET /api/together`（28 天热力图 + 本周排行） |

## 前端视图

`#/home` 学习概览（统计卡 + 词群图）· `#/book` 单词本 · `#/study` 学习卡片（空格翻面，1/2/3 评级）· `#/quiz` 训练场 · `#/affix` 词根词缀 · `#/similar` 形近词 · `#/read` 阅读点词 · `#/together` 一起背 · `#/atlas` 词群图 · `#/themes` 话题网络 · `#/theme/<话题>` 话题词群 · 词条详情抽屉 `#/word/<id>` · 编辑弹窗 `#/edit/<id>`。

### `#/atlas` 词群图（深色科技版）

按"中心词 → 义项 → 近义 / 搭配"三层铺开：中心词在圆点中心，义项绕中心均匀分布（金色，带 ①②③ 序号），每个义项下沿同方向继续向外挂近义词（绿色）与常见搭配（紫色），背景是网格 + 同心雷达环 + 十字参考线，连线上有流动虚线表示关系方向。

- 数据只走两个已有接口：`/api/search?q=` 定位词条 id（完全匹配优先），`/api/word/<id>` 取 `senses / synonyms / collocations / similar / affixes` 一整套外键关系，没有为这个页面新增后端接口。
- 位置由极坐标直接算（`x = cx + cos·r`，纵向再乘 0.82 压成椭圆），不用力导向迭代，首屏一次算完，切换词条只换数据不重排。
- **词群图之间可以互相跳**：点绿色近义词节点或右侧近义标签 → hash 变成 `#/atlas/desert`，直接换成 desert 的词群图；浏览器前进 / 后退、左上「← 返回」都能回上一步。
- **右侧是「一词多义 · 关系清单」**：列出每个义项的词性和近义 / 搭配数量，点义项按钮或图上金色节点会互相定位（滚动 + 高亮）。
- **图上就能编辑（增删改查）**：「编辑词群」复用单词本那套弹窗（`PUT /api/word/<id>`，含一词多义、近义、搭配、**形近词**四项的增删）；「＋ 新建单词」走朗文自动补全入库（`POST /api/word`）；「删除此词」走 `DELETE /api/word/<id>`（级联删子表）。保存后不跳走，图当场重画。关系少于 3 条的词，图下方会出现虚线「＋ 补关系」节点，点它直接进编辑。
- **形近词也能编辑**：编辑弹窗最后一块「形近词」直接读写 `similar_words / similar_groups` 两张表。一个组被多个词共享，所以这里编辑的是组 —— 保存时把「这个词的形近词」整体重写进它的主组，若它散落在多个组（旧数据里有 8 个词这样），保存后会统一归到最小的那个组，不会出现「删掉的词又冒出来」。同一个词在多个组时前端按词去重；词条详情里的「形近词」区块也改成常驻并带「编辑」按钮。
- 点击动作按节点类型区分：中心词 → 打开词条抽屉；义项 → 高亮右侧对应行；近义、形近、反向近义、搭配、右上快捷词 → 统一跳那个词的词群图（`#/atlas/<word>`）。也就是说图上每一个单词节点都能点进去看它自己的关系图，图与图之间可以一路点下去，再靠「← 返回」或浏览器后退一层层回来。
- **关系是双向连的，整张图连成一张网**：forward 走 `word_synonyms`（这个词把谁当近义），反向走同一张表的 `syn_word` 列——`/api/word/<id>` 会额外返回 `inbound`，即"哪些词把当前词列为近义"。所以 approach 图里有 method，点进 method 的图里也一定有 approach（粉色的「反向近义」节点）。形近（青色）来自 `similar_words` 分组，双向天然对称。
- **图上不画「词库里没有的词」**：`word_synonyms.syn_word` 是字符串不是外键，历史数据里有 1,218 条指向没录成词条的词（`boulder`、`espresso`、`added` 这类，其中 305 个是短语、60 个带连字符）。这些节点点进去只会落到「词库里没有这个词，它还没有自己的词群图」那一页，白点一次。所以 `/api/word/<id>` 现在用 `EXISTS (SELECT 1 FROM words WHERE word=s.syn_word)` 把它们挡掉，图上和右侧「关联词」清单都不再出现。数据本身没删，只是不显示——以后这些词补录成词条会自动回到图上。
- **同类关系收成"一束"，不再按 90° 撒一圈**：原来形近词（`similar`）和反向近义（`inbound`）各自按 `360/4` 均匀铺在整圈上，`shake` 的形近三个词 `shade / shape / shame` 就被撒到 -66°、114°、204° 三个方向，而 `shade` 恰好落在绿色近义扇形里，把 `wobble` 压住了。现在两类都改成"中心 → 一个枝节点（`形近` / `反向` 两个字的小圆）→ 各词沿同一段小弧排开"，形近固定左下（默认 118°）、反向固定右下（默认 42°），跟绿色那层「中心 → ①义项 → 各近义」是同一个结构，`shape / shade / shame` 挨在一起，一眼看出是一组。
  - 一束的跨度自适应：3 个词只占 28°、8 个形近词才铺到 90°，间距最小也有 10° 以上；节点放在 324 半径的新外环上，比义项近义的 272 环外 52px，不会再压住绿色。
  - `freeAnchor()` 会先把"已经被绿色占用的角度"和"左侧 180° 的主题枢纽"算进去，跟它们打架就左右挪 22°/40°/58°/76° 几档，所以 `assume`（3 义项，第三个在 150°）的形近束会自动挪到正下方，不会跟 `take on` 叠在一起。
  - 全库 5,702 个词按这套规则算过一遍，节点越界（出画布）**0 个**；`steep` / `bail` 这种形近 8 个、`decline` 这种近义 16 个的极端样本都摆得下。
- **节点之间做像素级避让，不只是把角度错开**：只比角度是不够的 —— 两个节点相差 30° 看着分开了，可 13 个字母的标签有 85px 宽，一圈排下来文字照样连成一片；中文义项标签（`②不受限制的；专制的` 约 150px）按每字 6.2px 估宽还会被低估一半，搭配节点压上去也测不出来。现在 `paintAtlas` 开头维护一张占位表 `occ`，每落一个节点就登记「圆心 + 圆半径 + 标签真实宽度 + 文字在圆上方还是下方」（中文按 11.5px/字、西文 6.2px/字估宽），新节点落位前做四种检查：圆撞圆、字框撞字框、字框撞圆、**对方字框撞我的圆**（这条是对称补的，`abroad` 的 `study abroad` 长标签就是这样压到「形近」枝节点上的），并留 7px 的视觉余量。
  - 近义节点改成交错摆：偶数个贴 272 环、文字在圆下方，奇数个退到 298 环、文字翻到圆上方，相邻两个既不同半径也不同行高；还撞就再加 24 半径（上限 320）。
  - 形近 / 反向两束交给 `placeCluster()`：13 个基准方向 × 5 档微偏移（0 / ±8 / ±16）逐个打分，枝节点冲突记 3 分、每个成员各记 1 分，0 分即用，全不行取最不坏的那个。
  - 搭配和「＋ 补关系」节点不再写死角度：常规位全撞就外扩到 232 / 252 / 272 三圈、按 15° 步长绕整圈找一个不压字的空位，宁可挂得远一点也不让字叠字。
- **这套布局的校验做了三遍**：① 全库 5,700 个词的几何模拟（`edgetest/audit_layout.py`，直接吃 `/api/word` 快照复刻一版坐标，两两判圆 / 字 / 字圆），改造前 **211 个词有重叠**，一步步收到 **0**；② 220 个真实词条在浏览器里渲染（形近最多 70 + 反向最多 50 + 多义项 40 + 多搭配 40 + 随机 80），用 `getBBox()` 拿真实文字框判定，连跑三遍都是 **0 重叠**；③ 人工看 `abroad / speaker / school / important / steep` 五张图（见 `screenshots/52~56`），形近束与搭配、近义扇与义项都分得开。
- 右侧除了义项清单，还有「关联词 · 通向其他词群图」一栏，把形近和反向近义全列出来，图上画不下的也点得到。
- 右上 HUD 实时显示节点数、连线数、义项数和当前中心词（如 `NODES 10 · EDGES 9 · SENSES 3 · APPROACH`）；义项最多画 6 个，再多留在右侧清单里，HUD 写成 `SENSES 6/8` 说明还有几条没上图。
- 点到的词如果词库里还没有，页面不会报错：不带空格的单词会自动调朗文补全释义、音标、义项并入库（`/api/def/<word>` → `POST /api/word`），然后直接画图；带空格的短语停在确认页，给「从朗文补全并生成词群图」「手动新建」两个按钮，避免每次点短语都白等网络。
- **顶部是三层词库索引**：`全部 + A~Z`（字母下方带该字母词数）→ `前两位字母`（MA / ME / MI …）→ 该组下按字母表顺序排列的词条 chip。进来就自动定位到当前词所在字母和字母组，并把高亮的当前词滚到可视区中间；点任意 chip 直接换那张图。词库里没有的字母组会灰掉，不会点了没反应。
- 第三层索引不是硬编码：点字母时一次拉完该字母的全部词（`/api/words?letter=x&size=600`，A 组 374 个、M 组 263 个都一次取完），前端按前两位字母分组。A-Z 各自多少词由新增的 `GET /api/letters`（一次 `GROUP BY substr(word,1,1)`）给出，前端缓存，切换词条不重复请求。
- 跳转输入框可以不管索引直接进图：输入任意单词回车 → `#/atlas/<word>`，词库里没有会走朗文自动补全那条路。
- **形近再补一层「拼写相似」**：资料里的形近组只收了教学上常一起讲的词，`abroad` 那组原本只有 `aboard` 一个——可 `road`、`broad`、`board`、`bored` 明明是同一串字母变出来的，图上却没有。`tools/build_spelling_index.py` 按四条规则把全库扫一遍：① 一个词里包着另一个（abroad 里的 road / broad，board 里的 keyboard）；② 只差一个字母（换一个 / 多一个 / 少一个）；③ 字母顺序换一下（board 与 broad 是同一组字母、form 与 from 换了相邻两个）；④ 辅音骨架相同（abroad / broad / board / bored / bread 都是 `brd`，而 dread 是 `drd`、spread 是 `sprd`、unload 是 `nld`，都进不来）。结果写成 `data/spelling_neighbors.json`，`/api/word` 在形近组之后再按这张表补到 **8 个**（形近束排在 324 环上，再多就挤成一团），补进来的节点标 `reason="拼写相似"`。
  - 为什么不直接写进 `similar_words`：那张表是资料 + 人工维护的，「编辑形近词」改的就是组，算法补的东西不该混进去。做成独立索引、读的时候并进来，随时能重算，也不会跟手改打架。
  - 顺手补了 `bored` 词条（词库原本没有）：按 `bore` 的风格填了中文释义、例句和词性，现在它和 `board` / `broad` / `beard` 互相都能点过去。
  - 全库分布：0 个形近 1,396 词、1~3 个 2,461 词、4~8 个 1,843 词，**没有一个超过 8 个**；抽 223 个词真实渲染查重叠，连跑三遍都是 0。
- **形近数据怎么来的**：`tools/merge_similar.py`，数据源是《大学英语四六级大纲词汇形近易混词》和《考研形近词整理》两份资料。四六级那份是 124 张表格，考研那份是纯段落（287 段、0 表格，且常有一行粘连多个词条，得用正则全文提取）。重建时先发现一个硬伤：早期导入只写了词没建组，`similar_words` 里有 781 条 `group_id` 为 NULL —— 形近查询都是按组 JOIN，这些词在界面上永远不会显示形近。脚本一次修掉它、并做三件事：① 保留全部现有组，只删成员少于 2 的；② 用连通分量把"跑偏"的组拆开（判据 `near()`：编辑距离 ≤1，或同首字母且距离 ≤2、长度差 ≤2，或等长且距离 ≤2，或短词是长词子串），拆了 5 组，比如 `metal/mental/model` 里的 model、`grand/grant/grind/grain/conversion/convention` 里的 conversion/convention；③ 按两份文档的编排补组，组上限 6 词、一个词最多进 4 组。
- **补组用的是链式聚类**，不是"和组内每个词都得像"：文档作者是按读音一路排下来的（`aloud → loud → lord` 像，再往后的 altitude 就换了一个音），硬要求两两相似会把半截整段丢掉，结果 `arise/raise/rise`、`contend/content`、`resemble/assemble` 这些就都没连上。改成"新词只要和上一个词像就并进来"之后，这几组都进库了；文档里的组和某个已有组重叠 ≥2 词时，是往那个组里追加新词（`content` 组吸收 `contend`），不会并排再建一个几乎一样的组。手动改过的组（`method/mode/model`）用固定表保护，脚本一律跳过 —— 早先靠 `reason` 里的"手动维护"四个字认人，但来源重标注会把这条线索冲掉，所以改成硬编码名单。
- 结果：**1,063 组 / 2,511 成员，`group_id` 与 `word_id` 都没空值，`PRAGMA foreign_key_check` 干净**。`reason` 字段把来源标成三类：`四六级 · 大纲词` 171 组、`考研 · 形近整理` 134 组、`历史归组 · 编辑距离` 757 组（另有 1 组手动维护），形近词页面每张卡片上都带着这个标签。`--dry` 可以先看会拆几组、加几组再决定写不写，落库前自动备份成 `words.db.before-merge.bak`；重跑是幂等的，第二次跑新增 0 组。
- **补词**：形近组里有十几个词是"资料里有、词库没有"（`ensue`、`skeptical`、`lessen`、`zealous`、`scared`、`inquire`、`reside`、`canon`、`adept` 这些），成员挂着 `word_id` 空值，点进去要先联网补词。`tools/add_missing_words.py` 借项目自己的两个接口把它们补齐：`/api/def/<word>` 取朗文释义、`POST /api/word` 入库，一次补了 17 个词，词库 5,652 → 5,669。补完再跑一次 `merge_similar.py`，空的 `word_id` 全部接上。
- 朗文回来的是英英释义，直接入库会让义项节点显示成一长串英文（`①good at something that needs care and skill`），和词库里中文释义的风格不一致。所以 `tools/fix_new_word_meanings.py` 把这 17 个词的释义按考研常考义改成中文，多余义项删掉（17 个词原来共 45 条义项，收成 21 条）。同一支脚本还把 `pos` 从朗文给的 `verb / adjective` 换成词库自己的语义主题分类（`情绪与情感`、`真伪、虚实与确定性`…）——这个字段在训练场里是用来挑同主题干扰项的，留成英文词性的话新词会凑不出四个选项。`adept` 由此并进 `adapt / adopt / adept` 三兄弟组。
- 另外清掉了 11 个"被别的组完全包含"的冗余子集组（比如 `endure/ensue` 已经在 `ensure/insure/assure/endure/ensue` 里），组数 1,074 → 1,063，页面不会出现两张几乎一样的卡片。
- 一个可以自查的信号：形近成员里出现 `word_id` 为空，说明那条词已经被删了（词一删，义项和词缀关联会跟着级联走，形近成员却只留个名字）。用 `tools/restore_deleted_words.py haul rear reign` 就能从 `words.db.before-merge.bak` 把词连同义项、词缀、形近外键一起搬回来，不用手工补数据。
- **近义词补全**：早期 `word_synonyms` 只有 133 条、覆盖 47 个词，5,669 个词里绝大多数点开词群图只有一个义项和一个「＋ 补关系」空节点——`adequate`（充足的）明明在库里能对上 `ample`（充足的）、`sufficient` / `enough`（足够的），却一条关系都没有。`tools/build_synonyms.py` 按释义把全库连起来：① 把每个词的主释义加各义项按顿号、逗号拆成"释义单元"；② 单元做归一化，去掉末尾的"的 / 地 / 得 / 性 / 化"和开头的"使 / 变得"，`充足的 / 足够的 / 足够` 才能对齐；③ 30 组常见近义写法（充足/足够/充分、放弃/抛弃/遗弃、减少/削减/降低…）归成同一个概念，光靠字符串相等会漏掉一大半；④ 同一个概念下的词互为近义，每词最多 4 个，按真题频次挑，结果可重复。
- 结果：**近义 133 → 5,413 条，覆盖 47 → 2,577 个词（45%）**。`adequate` 现在连 `ample / sufficient / enough / suffice`，`abandon` 连 `give up / desert / discard / ditch`，`reduce` 连 `fall / decline / decrease / ease`，`important` 连 `critical / key / essence` 这一支。
- 剩下 3,092 个词没有近义，不是脚本漏了，而是词库里一个概念只收了一个词：`apple`、`sandwich`、`zoo`、`corridor` 这些在全库找不到第二个同义词，硬连只会连出"同主题但不同义"的噪音（苹果和梨都算水果，不算近义）。这一类只能去外面问词典。
- **用朗文补齐剩下的近义**：朗文在线词典（ldoceonline.com）的词条页里藏着两处现成的同义数据——义项级的 `class="SYN"`（一个义项给一个词，`absurd` → `ridiculous`），和词条级的 `THESAURUS` 板块（`class="ThesBox"` → `Section` → `Exponent`，一组 4~9 个"表达同一意思的其他说法"，`stupid` 那组是 `silly / daft / dumb / foolish / unwise`）。`tools/ldoce_thes.py` 在原有 `ldoce.py` 上加了这层解析（顺手修了标签粘连：`in bad condition` 会被读成 `inbad`），`tools/build_synonyms_ldoce.py` 遍历全库 2,986 个实词写库。
- 三个坑：① 虚词（介词 / 连词 / 数词 / 代词 / 限定词 / 冠词）本来就没有同义词，跳过 115 个；② 库内 98.8% 的词只有一个义项（5,635 / 5,702），朗文一个词却常有十几个义项，"按义项序号对齐"必然对不上，改成"单义项就把该词的说法合并挂到这一条"；③ 合并会串义——`flight` 库内只有"航班"，朗文第二个义项是"一段楼梯"，把那一支的 `staircase` 挂上去就成了笑话，所以 SYN 只认朗文第一个义项、不含本词的组只在"全词只有一个同义场"时才用。
- `tools/link_syn_reverse.py` 再把关系补成双向：`staircase` 的近义里有 `flight`，就回给 `flight` 补一条，两个词的图能互相走过去。反向时对端有多义要按中文释义挑义项，挑不中就串义，所以 `flight → staircase` 这类少量残留还是手工清了。
- 结果：**近义 5,450 → 9,202 条，覆盖 2,600 → 3,507 个词（61.5%）**。`absurd` 从"只有一个义项、圈里空着"变成挂着 `ridiculous`，`cold` 一圈 `cool / freezing / chilly / icy / frosty / crisp / shivery`，`give` 连 `donate / award / present / confer / bestow`。图上每个义项最多摆 6 个近义节点（扇形展开，同义优先、剩下的位置留给替换与同类），更多的在右侧栏里全部列出。
- 剩下 2,195 个词是真没有同义词：`year`、`school`、`world`、`day`、`there`、`how` 这类基础名词和虚词，朗文页面里连 THESAURUS 板块都没有。它们的邻接靠形近组（长得像）和第五类同主题（同一题材）补足，不再硬凑近义。
- **关系分三档（`word_synonyms.kind`）**：`school` 这类词其实不缺"关系"，缺的是分类——它跟 `university / college` 在阅读题里能互换（`at school` ↔ `at university`），但严格说不是同义；跟 `campus / faculty / department` 不能互换，却属于同一个语义场，该一起记。于是加一列 `kind`：`synonym` 严格同义（句子互换不改意，9,207 条）、`replace` 阅读同义替换（20 条，学校五词互连）、`category` 同类词（114 条，学校周边 + 时间整族）。图上三档分别是绿 / 青绿 / 雾蓝，侧栏 chip 带"换""类"小角标，图例也拆成"近义（可互换）· 阅读替换 · 同类词"。
- 时间族连成一张网：`year / month / week / day / hour / minute / time / date / period / term / era / century / decade / season / age / moment / morning / afternoon / evening / night` 两两相邻的挂 3~10 条，`year` 一圈是 `month / day / decade / century / period / season / time / week / date / age`，`day` 一圈是 `year / month / week / date / morning / night / time / hour`。
- 顺手清掉的串义：`week` 释义录成了"周末"（`weekend` 才是周末，已改"周、星期"，并断开 `week → weekend`）；`time → consume`（"消磨时间"的动词义）、`minute → marginal`（"微小"的形容词义）、`term → item / word`、`education → educate` 都是词性不同或义项不同，删掉。
- 编辑保存不会冲掉标注：`_replace_children()` 重建义项前先把旧的 `(syn_word → kind)` 记下来，前端表单不传 `kind` 时按旧值回填，否则点一次"保存"就会把替换/同类全刷成严格同义。
- 搭配（`word_collocations`）仍是 91 条 / 45 个词，没有自动生成——搭配得靠语料或人工，按释义推不出来，留作后续手填。

### 删掉一个词，到底删了什么

词群图右下角有「删除此词」。它删的不只是 `words` 里那一行——把"词删了但图里还挂着"这条路堵上了：

- **主记录**：`DELETE /api/word/<id>` 删 `words`，义项、近义、搭配、词缀关联、单词本、学习记录、形近成员都靠外键级联跟着走。
- **别人指向它的近义**：`word_synonyms.syn_word` 存的是**字符串**，不是外键，级联够不着。以前删掉 `forsake`，`abandon → forsake` 那条记录还在，abandon 图上就继续把 forsake 画成绿色节点——看起来像没删掉。现在删除时按词名把这类记录一并清掉，接口会回一个 `cleaned` 数字告诉你清了几条。
- **朗文释义缓存**：`word_defs` 是"按词名"的词典缓存，删词时一起清，避免下次重新添加时取到旧数据。
- **索引 chip**：A–Z 索引里当前词会被插进 chip 行并高亮。词已不在库里时不再插，免得删完刷新还在字母行里看到它。
- **不再自动复活**：以前点图里一个词库没有的节点，会**自动**去朗文取词并写进库。删掉的词如果还被人引用，点一下就悄悄回来了，这是"删完刷新又出现"最直接的成因。现在只摆出「从朗文补全」按钮，用户点了才入库。

实测回归：建了一个测试词、给 `abandon` 加一条指向它的近义引用，再走删除——接口返回 `cleaned: 1`，abandon 的近义里立刻没有它，搜索为空，整页刷新后字母索引和词群图都不再出现。

### 农业词群：yield 的义项拆分

`yield` 原来只有一个义项「放弃、屈服、收益」，于是近义被自动连到 `desert / discard / ditch / hurl` 这一串"抛弃"——`hurl` 是"扔"，跟 yield 没关系。这是按释义字符串匹配的固有短板：一个词把几个不相干的义项塞进一行，匹配就会连带错。

`tools/add_agriculture.py` 把它拆成三个义项，各连各的：

- **① 产量；出产（粮食）** → `harvest`、`crop`、`output`
- **② 屈服；让步** → `surrender`、`submit`
- **③ 收益；利润** → `profit`

同时删掉了 `yield` 身上那 4 条错连，以及 5 个词（`abandon`、`desert`、`discard`、`ditch`、`hurl`）指向 `yield` 的旧记录——它们记的是"yield = 放弃"，现在不成立了。

补进来的 8 个词：`plow`、`fertilizer`、`irrigation`、`livestock`、`pesticide`、`ranch`、`manure`、`harvester`。加上库里原有的 33 个（`farm`、`crop`、`grain`、`wheat`、`harvest`、`sow`、`plough`、`irrigate`、`cattle`、`pasture`、`orchard`、`barn`…），`pos = 农业、种植与畜牧` 一共 41 个词。

近义按八条线连起来，读一篇农业文章时顺着图能一路走出去：

| 线索 | 连法 |
| --- | --- |
| 产量 / 收获 | `yield → harvest → reap → crop → grain → wheat / corn` |
| 播种 | `sow ↔ seed` |
| 耕作 | `cultivate ↔ plough ↔ plow` |
| 灌溉 | `irrigate ↔ irrigation` |
| 肥料 | `fertiliser ↔ fertilizer ↔ manure` |
| 牲畜 | `cattle ↔ livestock ↔ herd ↔ poultry` |
| 牧场 | `pasture ↔ ranch ↔ graze` |
| 土地 / 人 | `soil ↔ field`、`orchard ↔ plantation`、`peasant ↔ farmer`、`hay ↔ straw` |

另外建了一组形近：`sow / low / bow / row`（同韵 -ow，sow 是农业核心词），来源标 `-ow 同韵 · 读音形近`。

现在 41 个农业词里 30 个有近义关系，其余（`garden`、`greenhouse`、`weed` 这类）在库里找不到同义的第二词，硬连只会连出噪音，留空。踩过的坑记一笔：脚本第一版把单词名当 `word_id` 传进 `sense_id` 查询，46 条近义全挂成了 `sense_id = NULL`——图上义项下面一个词都没有。靠备份回滚重跑才发现，现在脚本会打印"未落到义项 N 条"，非 0 就是有问题。

### 话题网络：第 5 类关系（同主题）

词群图前面四层关系都要求"两个词在字面上真有关联"：义项是这个词自己的，近义是同义，搭配是固定说法，形近是拼写像。但读一篇讲碳排放交易的文章，`emission`、`allowance`、`tariff`、`deficit` 彼此既不同义也不形近，却总在同一类文章里扎堆出现——缺的正是"按文章题材"这一层，也就是图上橙色的第 5 类关系。

- **数据怎么来**：词库本来就有 129 个语义小类（`pos` 字段，如「农业、种植与畜牧」「健康、疾病与医疗」）。`tools/build_themes.py` 把小类归并成 9 个考研话题，再对跨话题的职业词单独补一条副主题（`president` 属人物与传记 + 政治与外交，`doctor` 属人物 + 医学），一个词最多挂两个话题，库内存成 `金融与经济,政治与外交` 这种形式。
- **九个话题**：金融与经济 189、政治与外交 236、人物与传记 478、社会与发展 466、旅游与文化 355、科技与人工智能 364、人文与社会思想 330、天文与自然 370、医学与健康 244，去重后 **2,933 / 5,702 词（51%）**。剩下 2,770 个是通用动词、副词、介词、数词——它们不属于任何题材，硬打标签会让每个话题都变成半座词库，所以留空。
- **图上怎么画**：话题作为橙色虚线枢纽固定在画布左侧外圈（`#ff9f43`，比近义节点大一号），一个词挂两个话题就上下排两个；点它进 `#/theme/<话题>`。侧栏多一块「同主题 · 第 5 类关系」，上面是话题名（带该话题总词数），下面是 14 个同话题词，可以直接跳过去。
- **14 个词怎么挑**：先给"同一个语义小类"的词（`yield` 先看到 `harvester`、`manure`、`ranch`、`pesticide`、`livestock`、`irrigation`、`plow`、`fertilizer`……），凑不满 14 个再用同话题的高频词补。这样点 `yield` 看到的是农业词，而不是话题里频次最高的 `world`、`water`。
- **话题词表页**（`#/theme/<话题>`）按真题频次列出该话题全部词，带本地筛选框（可搜拼写、中文释义、词性），点任意词进它自己的词群图。
- **补了 27 个话题核心词**：做完标签发现一批词根本不在库——`emission`、`ecosystem`、`extinction`、`sustainable`、`renewable`、`referendum`、`impeachment`、`sovereignty`、`pandemic`、`encryption`、`sensor`、`neural`、`merger`、`bankruptcy`、`cuisine`、`itinerary`、`souvenir`、`landmark`、`tourism` 等。`tools/add_theme_words.py` 走朗文接口补进来，`tools/fix_theme_meanings.py` 把英英释义换成中文、删掉用不上的边缘义项（`server` 的"分餐勺""发球者"），并把 `pos` 换成词库自己的语义小类——否则它们在图上是 `noun`，同主题推荐也匹配不到 `pollution` 这类词。现在全库 5,797 条义项没有一条是纯英文。
- **三遍校验**：① 九个话题各抽 14 个高频词人工看题材是否一致、99 个跨话题词是否合理；② 九个话题的 `/api/themes` 计数、`/api/theme` 计数、库内 `LIKE` 计数三者对齐，随机抽 12 个词核对 `/api/word` 返回的 `theme` 与库一致，空主题词返回 `null`；③ 三个话题页 DOM 实渲染词条数与接口完全相等（189 / 244 / 364），`yield`、`emission`、`president` 三张图的话题节点、侧栏 chip、图例、HUD 都对。

## 运行

```bat
:: 方式一：双击 start.bat（自动开浏览器）
:: 方式二：
.venv\Scripts\python.exe run_server.py
```

浏览器打开 http://127.0.0.1:5000

## 目录结构

```
第一个项目——英语单词/
├── app.py                 # 后端：页面路由 + 27 个 REST 接口
├── db.py                  # 建表 / 迁移 / 索引 / 连接池（WAL）
├── seed_data.py           # 词缀、精讲词、阅读文章、演示账号等种子数据
├── seed_db.py             # 幂等入库（可重复执行）
├── build_affix_links.py   # 预计算「词—词缀」关联
├── ldoce.py               # 朗文英英释义抓取 + 本地缓存
├── run_server.py          # 启动入口
├── words.db               # SQLite 数据库（含 -wal / -shm）
├── words.db.bak           # 改造前备份
├── start.bat              # 一键启动
├── requirements.txt
├── templates/             # index.html（SPA 外壳）、base/login/register
├── static/                # style.css（约 700 行）、app.js（约 1,200 行）
├── screenshots/           # 59 张运行截图
├── data/                  # 建库用原始数据（形近词、考研词表、词库导出）
└── tools/                 # 一次性数据导入/清洗脚本（不参与运行）
    ├── merge_similar.py        # 形近词组核查重建：保留人工组 + 拆噪声组 + 两份文档补组
    ├── add_missing_words.py    # 把形近组里缺词条的词用朗文补齐入库（17 个）
    ├── fix_new_word_meanings.py # 补进来的词改中文释义、砍掉多余义项、换成语义主题分类
    ├── restore_deleted_words.py # 词被误删后从备份搬回（连义项、词缀关联、形近外键）
    ├── build_synonyms.py       # 第一版近义：按中文释义 + 近义簇（133 → 5,413 条）
    ├── ldoce_thes.py           # 朗文词条页的 SYN / THESAURUS 同义组解析（带本地缓存）
    ├── build_synonyms_ldoce.py # 用朗文同义组遍历全库实词补近义（2,986 词）
    ├── link_syn_reverse.py     # 把近义补成双向，两个词的图能互相走过去
    ├── add_agriculture.py      # yield 拆义项 + 补 8 个农业词 + 把农业词连成一片
    ├── build_themes.py         # 129 个语义小类归并成 9 个考研话题 + 按词补副主题
    ├── add_theme_words.py      # 话题核心词缺失时用朗文补齐（27 个：emission / pandemic / merger…）
    ├── fix_theme_meanings.py   # 新补话题词的英英释义换中文、删边缘义项
    └── enrich_similar.py       # 早期版本（只读四六级表格 + 中心式自动归组），留作对照
```

## 面试讲点

1. **慢在哪**：先用 `curl` 计时定位到 `/api/words` 7.18 秒、5.94 MB，读代码发现 `_word_dict()` 对每个词查 3 次子表 → 1.7 万次 SQL。改造后 ≈20 ms，是**先量化再优化**的过程，不是凭感觉改。
2. **为什么不用 ORM / 不上 Vue**：数据是"一词多义 + 一义多词"的多层结构，手写 SQL 更好控制 `IN` 批量取数和索引；前端只有 11 个视图，原生 fetch + hash 路由足够，还能少 200 KB 打包体积。
3. **一致性**：外键 + `ON DELETE CASCADE` 之外，删除接口里显式再删子表（双保险）；单词本、学习流水都用唯一索引避免重复写入。
4. **可迁移**：数据访问集中在 `db.py`，换 MySQL 只需替换连接串与占位符。