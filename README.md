# 英语单词学习系统 WordNest（全栈版 · 求职项目）

Flask + SQLite 的英语单词学习系统：后端 48 个路由（42 个 `/api` 接口 + 5 个页面/账号路由 + 静态资源），前端是原生 JS 单页应用（11 个视图 + 详情抽屉 + 编辑弹窗 + 极坐标词群图），所有列表、统计、增删改都真实落库，没有一处假数据。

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

## 数据库设计（18 张表，主外键串起来）

> 下表规模为 2026-12-17 实际库的统计值（由 `sqlite_master` + 各表 `COUNT(*)` 直接量出）。

| 表 | 规模 | 说明 | 关联 |
| --- | --- | --- | --- |
| `words` | 6,590 | 单词主表（拼写/音标/语义小类 `pos`/释义/难度/真题频次/**话题大类**） | 被下面 11 张表引用 |
| `word_senses` | 7,486 | 一词多义：词性 + 释义 + 例句 + 例句翻译 | `word_id → words.id` 级联删除 |
| `word_synonyms` | 17,374 | 一义多词：按 `sense_id` 挂在具体义项上，近义 + 阅读替换 + 同类；`kind` 分严格同义 / 阅读替换 / 同类词 | `word_id → words.id`、`sense_id → word_senses.id` |
| `word_collocations` | 95 | 常见搭配：短语 + 释义 + 例句 | `word_id → words.id` |
| `word_defs` | 5,108 | 朗文英英释义缓存 | `word_id` |
| `affixes` | 140 | 前缀 / 词根 / 后缀，含含义与例词 | — |
| `word_affixes` | 3,611 | 词—词缀关联（预计算） | `word_id`、`affix_id` 双向索引 |
| `similar_groups` | 1,107 | 形近词组（长得像、易混），带 `reason` 标注来源（含镜像词） | — |
| `similar_words` | 2,604 | 形近组成员，`group_id` / `word_id` 全非空 | `group_id → similar_groups.id`、`word_id → words.id` |
| `similar_hidden` | 45 | 用户手工隐藏的形近词，命中后不再显示 | `word_id` |
| `themes` | 94 | 话题：大类 + 细分 + 词数，用户可自建 | — |
| `theme_overrides` | 45 | 手工改过话题的词，`word_id` 主键 | `word_id → words.id` 级联删除 |
| `users` | 8 | 用户 + 昵称 + 密码哈希 | — |
| `user_words` | 99 | 单词本：`learning` / `mastered` / 收藏 | `user_id`、`word_id` 唯一索引 |
| `study_logs` | 1,372 | 学习流水（认识/模糊/不认识 + 日期） | `user_id`、`word_id`、`day` 索引 |
| `quiz_records` | 193 | 训练答题记录 | `user_id`、`word_id` 索引 |
| `writing_phrases` | 30 | 作文句式：分类 + 句式 + 中文 + 例句 + 备注 + 关联词 | `created_by → users.id` |
| `reading_synonyms` | 830 | 阅读同义替换：中文义项 + 英文词/短语 + 语气（褒/中/贬/连） | `word_id → words.id ON DELETE SET NULL` |

关联链路：`words` 为中心，向下挂义项 → 义项挂近义词 → 词挂搭配 / 词缀 / 形近组；向上通过 `user_words`、`study_logs`、`quiz_records` 挂到 `users`，一个词能同时查到"它有哪些义项、每个义项的近义、哪些用户学过、在哪些文章里出现"。

## 性能：把 7 秒的首屏改成 39 毫秒

原始版本 `/api/words` 一次性把 5,657 个单词连同全部子表塞给浏览器，`_word_dict()` 对每个词查 3 次子表，约 1.7 万次 SQL（典型 N+1）：

| 接口 | 改造前 | 改造后 |
| --- | --- | --- |
| `GET /api/words` | 7,181 ms / 5.94 MB | 9.8 ms / 4.4 KB（`?page=1&size=24` 分页） |
| `GET /api/overview` | — | ≈28 ms / 2.5 KB（只回统计，不回明细） |
| 单词详情 | 混在大包中 | ≈23 ms / 4.3 KB，按需拉取 |

具体做法：

1. **列表分页 + 详情按需**：列表只回 `id/word/phonetic/pos/meaning/freq`，点开某词才请求 `/api/word/<id>` 拿义项、近义、搭配、词缀、英译。
2. **消灭 N+1**：所有子表查询改成 `WHERE word_id IN (...)` 批量取回，在 Python 里按 `word_id` 分组拼装，SQL 次数从 O(n) 降到 O(1)。
3. **预计算关联**：词—词缀关系由 `build_affix_links.py` 离线算好写进 `word_affixes`，查询不再现场做字符串匹配。
4. **索引 + WAL**：`words.word`、`word_senses.word_id`、`word_affixes.affix_id`、`study_logs(user_id, day)` 等 24 个索引；`journal_mode=WAL`、`synchronous=NORMAL`，读写不互相阻塞。
5. **前端只拉需要的**：词表滚到底才请求下一页（一次 20 条，`IntersectionObserver` 触底续拉，没有页码按钮），搜索走 `/api/search`（`LIMIT 20`），词群图只取骨架节点。

## 实测基线（2026-12-17，127.0.0.1:5001，本机 Windows）

登录态各跑 5 次取中位数（脚本：`%TEMP%\_bench3.py` 同款逻辑，服务为单进程 Werkzeug）：

| 接口 | 中位耗时 | 响应体 |
| --- | --- | --- |
| `GET /api/health` | 11.1 ms | 0.1 KB |
| `GET /api/words?page=1&size=24` | 9.8 ms | 4.4 KB |
| `GET /api/words?page=200&size=24` | 11.9 ms | 5.0 KB |
| `GET /api/overview` | 13.8 ms | 2.5 KB |
| `GET /api/search?q=abandon` | 19.9 ms | 0.3 KB |
| `GET /api/search?q=购买`（走义项表） | 24.9 ms | 2.8 KB |
| `GET /api/search?q=suceptible`（拼写纠错，全表扫） | 37.0 ms | 0.4 KB |
| `GET /api/word/<id>` | 15.9 ms | 1.5 KB |
| `GET /api/graph?word=attain` | 26.6 ms | 10.2 KB |
| `GET /api/themes`（94 个话题） | 13.6 ms | 12.4 KB |
| `GET /api/reading-syn`（830 条全量） | 16.1 ms | 128.6 KB |

对比改造前：`/api/words` 全量 6,590 词 7,181 ms / 5.94 MB → 现在 9.8 ms / 4.4 KB，两个数量级的差距来自分页 + 批量子表 + 预计算。

## 部署（Docker 一条命令）

仓库里已经有 `Dockerfile` / `.dockerignore` / `requirements-deploy.txt` / `wsgi.py`，本机与云主机同一套：

```bash
docker build -t wordnest .
docker run -d --name wordnest -p 8000:8000 \
  -e WORDNEST_SECRET=<随机串> -v wordnest_data:/data wordnest
curl -s http://127.0.0.1:8000/api/health     # {"ok":true,"db":"ok","words":6590}
```

- `WORDS_DB` 指向 `/data/words.db`，数据库放命名卷，重建镜像不丢数据；`gunicorn -w 1 --threads 4` 是照顾 SQLite + WAL 的写锁。
- 本地也可以把配置写进 `.env`（模板见 `.env.example`，已被 git 忽略），`run_server.py` / `wsgi.py` 启动时自动读取；容器里优先用 `-e` 传环境变量。
- 截图、`.venv`、原始语料工具都在 `.dockerignore` 里，镜像里不带，构建上下文约 20 MB。
- 三种部署方式（本机 / Docker / 免费平台）、nginx 反代、上线检查表、回滚与在线备份见 [`docs/deploy.md`](docs/deploy.md)；学生党「0 元先用隧道、再上学生机」的完整命令见 [`docs/deploy-student.md`](docs/deploy-student.md)；48 条路由的清单（方法/路径/鉴权/一句话说明）见 [`docs/api.md`](docs/api.md)，由 `tools/dump_routes.py` 生成，改路由后重跑即可。

## 安全边界（都有回归用例兜着）

| 措施 | 做法 | 验证 |
| --- | --- | --- |
| 响应头 | `X-Content-Type-Options: nosniff`、`X-Frame-Options: SAMEORIGIN`、`Referrer-Policy`、`Permissions-Policy` 统一在 `after_request` 里加；`/api/*` 另加 `Cache-Control: no-store` | `tests/test_security.py::test_security_headers` |
| 演示账号 | `/demo` 一键登录默认开（本地演示用），公网部署设 `WORDNEST_DEMO=0` 直接 404 | `test_demo_login_can_be_disabled` |
| 会话 Cookie | `HttpOnly` + `SameSite=Lax`；上 HTTPS 时设 `WORDNEST_HTTPS=1` 自动带 `Secure` | `test_session_cookie_flags` |
| 跨站写请求 | 改数据的接口必须带 `X-Requested-With: XMLHttpRequest`，或 Origin/Referer 与本机同源；前端 `api()` 已统一加这个头 | 跨站 `Origin: evil.example` → 403；同源头 → 200 |
| 登录撞库 | 同一 IP 5 分钟内失败 8 次即锁，返回 429（窗口与阈值可用环境变量调） | `test_login_throttle` |
| 注册灌号 | 同一 IP 1 小时最多注册 5 个号；用户名限中英文/数字/下划线/点/横线，密码 6~128 位 | `test_register_rate_limited`、`test_register_rejects_bad_username` |
| 路径参数 | `/api/def/<word>`、`/api/audio/<word>` 只放行英文词条字符，`../etc/passwd` 直接 400 | `test_def_rejects_non_word` |
| 超大整数 | 20 位 id 先判范围，不让 SQLite 抛 `OverflowError` | `test_word_detail_huge_id` |
| 页码越界 | 末页之后统一钳到最后一页，不再回一屏空列表 | `test_page_is_clamped` |
| 密钥 | 只从 `WORDNEST_SECRET` 读，仓库里不存真密钥；`.env.example` 给出模板 | 未设置时启动会 warn |

## 质量保障（pytest 回归 + GitHub Actions）

- **41 条接口 / 安全 / 写闭环回归**：`tests/test_search.py` 6 条、`tests/test_api.py` 13 条、`tests/test_security.py` 12 条、`tests/test_crud.py` 7 条（单词/近义/单词本/句式/替换/话题新增→读回→改→删，含重名 409）、`tests/test_smoke.py` 1 条（21 个只读接口逐个断言 200 + `ok:true`）、`tests/test_env.py` 2 条。
- **不碰生产库**：`tests/conftest.py` 用 `VACUUM INTO` 把 `words.db` 复制到临时目录，再通过 `WORDS_DB` 环境变量指过去，跑完即弃。
- **统一错误出口**：`/api/*` 一律回 JSON（`{"code": 404, "msg": "…", "ok": false}`），页面路由回 HTML；接口层不再回一段 HTML 让 `fetch` 解析失败。
- **依赖锁版本**：`requirements.txt` 精确到小版本（Flask 3.1.3 / Werkzeug 3.1.9 / Jinja2 3.1.6 …），开发依赖单独放 `requirements-dev.txt`（pytest 8.3.4）。
- **CI**：`.github/workflows/ci.yml`，push / PR 触发，Ubuntu + Python 3.13 安装依赖后跑 pytest；另一个 job 构建镜像并在容器里打 `/api/health`。
- **本地跑法**：项目根执行 `.venv\Scripts\python.exe -m pytest`，实测 **41 passed / 1.8 s**。
- **许可**：MIT（`LICENSE`）。

## 接口一览（42 个 `/api` 接口）

> 约定：读接口只认 GET；写接口（POST / PUT / DELETE）必须带 `X-Requested-With: XMLHttpRequest`（前端 `api()` 统一加，脚本调用请自行补上）。所有响应都是 `{"ok": true/false, …}`，失败时额外带 `code`。

| 分类 | 接口 |
| --- | --- |
| 健康检查 | `GET /api/health`（只回词数与库状态，探活用，不需要登录） |
| 概览 | `GET /api/overview`（词数/义项/词缀/关联/今日/连续天数/正确率/A-Z 分布） |
| 词库 | `GET /api/words`（分页、按字母、按频次、搜索，`size` 上限 600；前端滚到底自动续拉，不翻页）、`GET /api/search`、`GET /api/word/<id>`、`GET /api/letters`（A-Z 各首字母词数，给索引条用） |
| 词条维护 | `POST /api/word`、`PUT /api/word/<id>`、`DELETE /api/word/<id>`（级联删义项/近义/搭配/关联） |
| 义项 / 近义 | `PUT /api/sense/<id>`、`POST /api/synonym`、`DELETE /api/synonym/<id>`、`GET /api/sense-suggest?meaning=&wid=`（按中文语义簇给这个义项找全库同义说法） |
| 词根词缀 | `GET /api/affixes`、`GET /api/affix/<id>` |
| 形近 / 词群 | `GET /api/similar`（含「拼写里包着它」的拆法）、`GET /api/similar_groups`、`GET /api/graph` |
| 词形拆解 | `GET /api/contain?short=&type=&q=`（1,043 个短词 / 1,960 对包含关系，按短词字母序） |
| 话题网络 | `GET /api/themes`（94 个话题：大类 + 细分 + 词数）、`GET /api/theme/<name>`（某话题全部词，按字母序） |
| 作文句式 | `GET /api/writing`（7 类分组，组内字母序）、`POST /api/writing`、`PUT /api/writing/<id>`、`DELETE /api/writing/<id>` |
| 阅读替换 | `GET /api/reading-syn`（按中文义项分组，组内字母序）、`POST /api/reading-syn`、`PUT /api/reading-syn/<id>`、`DELETE /api/reading-syn/<id>` |
| 单词本 | `GET /api/book`、`POST /api/book`（添加/移除）；`GET /api/book.csv` 导出 CSV（带 BOM，Excel 直接打开） |
| 学习 | `GET /api/study`（学习队列）、`POST /api/study/log`（认识/模糊/不认识） |
| 训练 | `GET /api/quiz`（四选一，干扰项同词性）、`POST /api/quiz/log` |
| 词典 | `GET /api/def/<word>`（朗文英英释义，带本地缓存）、`GET /api/audio/<word>?accent=us\|uk`（发音，取一次落盘） |

## 前端视图

`#/home` 学习概览（统计卡 + 词群图）· `#/book` 单词本 · `#/affix` 词根词缀 · `#/similar` 形近词 · `#/contain` 词形拆解 · `#/atlas` 词群图 · `#/themes` 话题网络 · `#/theme/<话题>` 话题词群 · `#/writing` 作文句式 · `#/syn` 阅读替换 · 词条详情抽屉 `#/word/<id>` · 编辑弹窗 `#/edit/<id>`。

### `#/atlas` 词群图（深色科技版）

按"中心词 → 义项 → 近义 / 搭配"三层铺开：中心词在圆点中心，义项绕中心均匀分布（金色，带 ①②③ 序号），每个义项下沿同方向继续向外挂近义词（绿色）与常见搭配（紫色），背景是网格 + 同心雷达环 + 十字参考线，连线上有流动虚线表示关系方向。

- 数据只走两个已有接口：`/api/search?q=` 定位词条 id（完全匹配优先），`/api/word/<id>` 取 `senses / synonyms / collocations / similar / affixes` 一整套外键关系，没有为这个页面新增后端接口。
- 位置由极坐标直接算（`x = cx + cos·r`，纵向再乘 0.82 压成椭圆），不用力导向迭代，首屏一次算完，切换词条只换数据不重排。
- **词群图之间可以互相跳**：点绿色近义词节点或右侧近义标签 → hash 变成 `#/atlas/desert`，直接换成 desert 的词群图；浏览器前进 / 后退、左上「← 返回」都能回上一步。
- **右侧是「一词多义 · 关系清单」**：列出每个义项的词性和近义 / 搭配数量，点义项按钮或图上金色节点会互相定位（滚动 + 高亮）。
- **图上就能编辑（增删改查）**：「编辑词群」复用单词本那套弹窗（`PUT /api/word/<id>`，含一词多义、近义、搭配、**形近词**四项的增删）；「＋ 新建单词」走朗文自动补全入库（`POST /api/word`）；「删除此词」走 `DELETE /api/word/<id>`（级联删子表）。保存后不跳走，图当场重画。关系少于 3 条的词，图下方会出现虚线「＋ 补关系」节点，点它直接进编辑。
- **近义 / 搭配都能选「挂在哪个义项」**：弹窗里每一行近义、每一行搭配都带一个下拉（`不指定 / ① 放弃，中止 / ② 抛弃，遗弃 / …`，选项直接显示义项释义，不用记序号），选完保存，紫色搭配节点就会挂到对应义项那一侧。以前搭配行没有这个选项，新加的搭配一律成了"游离搭配"悬在中心，91 条里有 31 条是这么来的——现已按语义全部归位到义项。
- **形近词也能编辑**：编辑弹窗最后一块「形近词」直接读写 `similar_words / similar_groups` 两张表。一个组被多个词共享，所以这里编辑的是组 —— 保存时把「这个词的形近词」整体重写进它的主组，若它散落在多个组（旧数据里有 8 个词这样），保存后会统一归到最小的那个组，不会出现「删掉的词又冒出来」。同一个词在多个组时前端按词去重；词条详情里的「形近词」区块也改成常驻并带「编辑」按钮。
- 点击动作按节点类型区分：中心词 → 打开词条抽屉；义项 → 高亮右侧对应行；近义、形近、反向近义、搭配、右上快捷词 → 统一跳那个词的词群图（`#/atlas/<word>`）。也就是说图上每一个单词节点都能点进去看它自己的关系图，图与图之间可以一路点下去，再靠「← 返回」或浏览器后退一层层回来。
- **关系是双向连的，整张图连成一张网**：forward 走 `word_synonyms`（这个词把谁当近义），反向走同一张表的 `syn_word` 列——`/api/word/<id>` 会额外返回 `inbound`，即"哪些词把当前词列为近义"。所以 approach 图里有 method，点进 method 的图里也一定有 approach（粉色的「反向近义」节点）。形近（青色）来自 `similar_words` 分组，双向天然对称。
- **图上不画「词库里没有的词」**：`word_synonyms.syn_word` 是字符串不是外键，历史数据里有 1,198 条指向没录成词条的词（`boulder`、`espresso`、`added` 这类，其中 305 个是短语、60 个带连字符）。这些节点点进去只会落到「词库里没有这个词，它还没有自己的词群图」那一页，白点一次。所以 `/api/word/<id>` 现在用 `EXISTS (SELECT 1 FROM words WHERE word=s.syn_word)` 把它们挡掉，图上和右侧「关联词」清单都不再出现。数据本身没删，只是不显示——以后这些词补录成词条会自动回到图上。
- **同类关系收成"一束"，不再按 90° 撒一圈**：原来形近词（`similar`）和反向近义（`inbound`）各自按 `360/4` 均匀铺在整圈上，`shake` 的形近三个词 `shade / shape / shame` 就被撒到 -66°、114°、204° 三个方向，而 `shade` 恰好落在绿色近义扇形里，把 `wobble` 压住了。现在两类都改成"中心 → 一个枝节点（`形近` / `反向` 两个字的小圆）→ 各词沿同一段小弧排开"，形近固定左下（默认 118°）、反向固定右下（默认 42°），跟绿色那层「中心 → ①义项 → 各近义」是同一个结构，`shape / shade / shame` 挨在一起，一眼看出是一组。
  - 一束的跨度自适应：3 个词只占 28°、8 个形近词才铺到 90°，间距最小也有 10° 以上；节点放在 324 半径的新外环上，比义项近义的 272 环外 52px，不会再压住绿色。
  - `freeAnchor()` 会先把"已经被绿色占用的角度"和"左侧 180° 的主题枢纽"算进去，跟它们打架就左右挪 22°/40°/58°/76° 几档，所以 `assume`（3 义项，第三个在 150°）的形近束会自动挪到正下方，不会跟 `take on` 叠在一起。
  - 全库 5,702 个词按这套规则算过一遍，节点越界（出画布）**0 个**；`steep` / `bail` 这种形近 8 个、`decline` 这种近义 16 个的极端样本都摆得下。
- **形近束按「图上还剩多少地方」决定画几个（2026-12-09）**：以前写死 `SIM_DRAW_MAX = 4`，`face` 明明有 12 个形近却只画 `cafe / fade / fact / facet` 加一个「＋8」，底下空着一大片。现在从"全部画上"开始试，按标签真实宽度算角距、逐个过占位表，装不下才减一个；方向在 30°–150° 之间每 3° 滑一遍，五套半径/排数（300 / 330 / 300+256 / 330+286 / 340+300+260）依次试，先用 16px 空隙，排不下再压到 12px。`face` 12 个全展开，`out` 23 个画 19 个，`care` 28 个画 12 个。
- **画不下的还能翻页**：`＋N` 现在可点，点一下就把下一批形近词换上来（`bear` 23 个：第一页 13 个，第二页 `pear / rear / tear / wear / year / barge / brace / brave`…），图例里也写明了这条。右侧「关联词」始终是全集，不会漏词。翻页状态挂在 `S.atlasSim`，换词自动回到第一页。
- 全库 6,889 个词重画三遍：标签×圆重叠 **0**、运行时异常 **0**；仍有 183 个词（2.7%）出现「＋N」，都是三四个字母、形近 14–25 个的短词，一页已排到 10–21 个。统计脚本 `tools/fan_fold_stat.mjs`。
- **节点之间做像素级避让，不只是把角度错开**：只比角度是不够的 —— 两个节点相差 30° 看着分开了，可 13 个字母的标签有 85px 宽，一圈排下来文字照样连成一片；中文义项标签（`②不受限制的；专制的` 约 150px）按每字 6.2px 估宽还会被低估一半，搭配节点压上去也测不出来。现在 `paintAtlas` 开头维护一张占位表 `occ`，每落一个节点就登记「圆心 + 圆半径 + 标签真实宽度 + 文字在圆上方还是下方」（中文按 11.5px/字、西文 6.2px/字估宽），新节点落位前做四种检查：圆撞圆、字框撞字框、字框撞圆、**对方字框撞我的圆**（这条是对称补的，`abroad` 的 `study abroad` 长标签就是这样压到「形近」枝节点上的），并留 7px 的视觉余量。
  - 近义节点改成交错摆：偶数个贴 272 环、文字在圆下方，奇数个退到 298 环、文字翻到圆上方，相邻两个既不同半径也不同行高；还撞就再加 24 半径（上限 320）。
  - 形近 / 反向两束交给 `placeCluster()`：13 个基准方向 × 5 档微偏移（0 / ±8 / ±16）逐个打分，枝节点冲突记 3 分、每个成员各记 1 分，0 分即用，全不行取最不坏的那个。
  - 搭配（紫）**整词打成一簇**，不是各贴各的义项：一个词的所有搭配先算一个"锚定方向"——取有搭配的那几个义项的**向量加权平均**（按各义项的搭配条数加权），再沿这个方向一层层外推 `232 → 250 → 268 → 286 → 302` 找空位，簇内按义项顺序以 22° 并排（节点多时自动收窄，跨度上限约 80°），偏移封顶 ±42°，每条仍连回自己的义项、悬停义项照样高亮它。
    - 为什么这么定：用户看到 `trip` 后提的口径——`trip over` 属于「绊倒」，但和 `business trip / round trip` 挨在一起更好认。紫色自成一个"搭配带"，比每条严格贴着自己的义项更好读。
    - 只有一个义项有搭配时（`abandon`、`consume`），加权平均就等于那个义项的方向，和以前完全一样；跨义项的（45 个词里 26 个）簇心落在两个义项之间，三个紫连成一片。
    - 历史：最早是每个搭配各自从 ±72° 找位、撞了"绕整圈随便找"，`abandon` 两个紫被甩到画布左上和正下；后来改成"同一义项打包成束"，解决了散开，但仍各贴各的义项；现在再进一步整词一簇。
    - 校验：45 个带搭配的词全量渲染量坐标，簇内最大间距 2 个紫时 77–91px、3 个紫时 151–174px，无游离搭配，义项与搭配的连线一条不少。
  - 「＋ 补关系」节点仍按 15° 步长绕一圈找空位。
- **这套布局的校验做了三遍**：① 全库 5,700 个词的几何模拟（`edgetest/audit_layout.py`，直接吃 `/api/word` 快照复刻一版坐标，两两判圆 / 字 / 字圆），改造前 **211 个词有重叠**，一步步收到 **0**；② 220 个真实词条在浏览器里渲染（形近最多 70 + 反向最多 50 + 多义项 40 + 多搭配 40 + 随机 80），用 `getBBox()` 拿真实文字框判定，连跑三遍都是 **0 重叠**；③ 人工看 `abroad / speaker / school / important / steep` 五张图（见 `screenshots/52~56`），形近束与搭配、近义扇与义项都分得开。
- 右侧除了义项清单，还有「关联词 · 通向其他词群图」一栏，把形近和反向近义全列出来，图上画不下的也点得到。
- 右上 HUD 实时显示节点数、连线数、义项数和当前中心词（如 `NODES 10 · EDGES 9 · SENSES 3 · APPROACH`）；义项最多画 6 个，再多留在右侧清单里，HUD 写成 `SENSES 6/8` 说明还有几条没上图。
- 点到的词如果词库里还没有，页面不会报错：不带空格的单词会自动调朗文补全释义、音标、义项并入库（`/api/def/<word>` → `POST /api/word`），然后直接画图；带空格的短语停在确认页，给「从朗文补全并生成词群图」「手动新建」两个按钮，避免每次点短语都白等网络。
- **顶部是三层词库索引**：`全部 + A~Z`（字母下方带该字母词数）→ `前两位字母`（MA / ME / MI …）→ 该组下按字母表顺序排列的词条 chip。进来就自动定位到当前词所在字母和字母组，并把高亮的当前词滚到可视区中间；点任意 chip 直接换那张图。词库里没有的字母组会灰掉，不会点了没反应。
- 第三层索引不是硬编码：点字母时一次拉完该字母的全部词（`/api/words?letter=x&size=600`，A 组 374 个、M 组 263 个都一次取完），前端按前两位字母分组。A-Z 各自多少词由新增的 `GET /api/letters`（一次 `GROUP BY substr(word,1,1)`）给出，前端缓存，切换词条不重复请求。
- 跳转输入框可以不管索引直接进图：输入任意单词回车 → `#/atlas/<word>`，词库里没有会走朗文自动补全那条路。
- **形近再补一层「拼写相似」**：资料里的形近组只收了教学上常一起讲的词，`abroad` 那组原本只有 `aboard` 一个——可 `road`、`broad`、`board`、`bored` 明明是同一串字母变出来的，图上却没有。`tools/build_spelling_index.py` 按四条规则把全库扫一遍：① 一个词里包着另一个（abroad 里的 road / broad，board 里的 keyboard）；② 只差一个字母（换一个 / 多一个 / 少一个）；③ 字母顺序换一下（board 与 broad 是同一组字母、form 与 from 换了相邻两个）；④ 辅音骨架相同（abroad / broad / board / bored / bread 都是 `brd`，而 dread 是 `drd`、spread 是 `sprd`、unload 是 `nld`，都进不来）。结果写成 `data/spelling_neighbors.json`，`/api/word` 在形近组之后再按这张表补齐（补进来的节点标 `reason="拼写相似"`）。**这张表是双向的**：`fit` 的形近里有 `wit`，`wit` 的形近里就一定有 `fit`。
  - 为什么不直接写进 `similar_words`：那张表是资料 + 人工维护的，「编辑形近词」改的就是组，算法补的东西不该混进去。做成独立索引、读的时候并进来，随时能重算，也不会跟手改打架。
  - **「一个词里包着另一个」这条单独收紧过一次**：原来只要求「短的是长的子串 + 长度差 ≤3 + 短词不在功能词表」，而 `off / out / over / under` 正躺在功能词表里，`offend` 的图上就只剩 `end / defend / depend`，明明词里整个 `off` 一点不露头。改了三处：① 把这四个从功能词表里放出来（它们是构词成分，不是 the / of 那种虚词）；② 长度差上限 3 → 6，`offspring`（off+spring）、`outside`（out+side）、`underground`（under+ground）才连得上；③ 加一道「挖掉短词、看剩下那块是什么」的校验 —— 剩下是个词（off+end、bed+room、note+book）、是派生后缀（off+er、work+ing）、是复数标记（book+s）才算真构词，剩下是 `fri`、`accu`、`leg` 这种碎块的（fri+end、accu+rate、leg+end）一律不收。真构词记 6 分、夹在中间的巧合记 5 分，排序时前者永远靠前 —— 所以 `out` 的图上排的是 `outbreak / outcome / outdoor / outfit / outlet / output / outset`，而不是碰巧夹着一个 out 的 `mouth / south / youth`。
  - 还有两个小口子：`car / ear / ten / ice / war` 在英语里不参与构词，它们的「包含」纯属字母凑巧（ten ⊂ often / rotten / tenant、ice ⊂ justice / notice），直接排除；三个字母的短词碰上 `-er / -age / -ual` 这类弱后缀时只给 5 分（man+age=manage、man+ual=manual 是巧合，而 man+kind=mankind 不是）。
  - 全库跑完 **727 个短词、1,165 对真构词关系，4,089 个词有拼写邻居、共 17,346 条（8,673 对无向）**；`offend` 的图上现在有 `off`，`off` 的图上把 `layoff / offend / office / offset / offspring / offer / coffee` 一次列全，`out` 一族 26 个、`over` 25 个、`under` 12 个、`able` 21 个、`man` 21 个。
  - 顺手补了 `bored` 词条（词库原本没有）：按 `bore` 的风格填了中文释义、例句和词性，现在它和 `board` / `broad` / `beard` 互相都能点过去。
  - 分布与对称性：拼写索引覆盖 4,089 个词、17,346 条邻居（8,673 对），每词邻居中位数 3 个、95% 在 12 个以内、最多的短词（`out` / `care` / `east`）到 27 个。**每条边两头都写全** —— 早先每词只保留 top-8，导致 15% 的边是单向的（`wit` 的形近里有 `fit`，`fit` 那边 8 个名额被 `sit / pit / kit / hit / fix / fat / bit / outfit` 占满，`wit` 排到第 9 挤不进来）。现在的做法是：先各取前 8，再把「别人把我列进前 8」的那一侧补回来，宁可短词多几个邻居，也不让关系一边有一边没有；`tools/build_spelling_index.py` 收尾时会自查「单向边必须 0 条」。接口返回的「形近」= 人工组（全组）＋ 拼写补充（全量，不再截到 8），两份各自双向，合起来必然对称；`sand` 同时属于 `said / sail` 和 `sound / round / wound / bound / found / hound / pound` 两族，最后是 9 个。图上一束最多画 10 个，多出来的收成一枚「＋N」（悬浮提示见右侧），右侧「关联词」按字母序把全部成员列全。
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
- 结果：**近义 5,450 → 9,202 条，覆盖 2,600 → 3,507 个词（61.5%）**。`absurd` 从"只有一个义项、圈里空着"变成挂着 `ridiculous`，`cold` 一圈 `cool / freezing / chilly / icy / frosty / crisp / shivery`，`give` 连 `donate / award / present / confer / bestow`。图上每个义项最多摆 12 个近义节点（扇形展开，同义优先、剩下的位置留给替换与同类），更多的在右侧栏里全部列出。
- 剩下 2,195 个词是真没有同义词：`year`、`school`、`world`、`day`、`there`、`how` 这类基础名词和虚词，朗文页面里连 THESAURUS 板块都没有。它们的邻接靠形近组（长得像）和第五类同主题（同一题材）补足，不再硬凑近义。
- **关系分三档（`word_synonyms.kind`）**：`school` 这类词其实不缺"关系"，缺的是分类——它跟 `university / college` 在阅读题里能互换（`at school` ↔ `at university`），但严格说不是同义；跟 `campus / faculty / department` 不能互换，却属于同一个语义场，该一起记。于是加一列 `kind`：`synonym` 严格同义（句子互换不改意，10,044 条）、`replace` 阅读同义替换（20 条，学校五词互连）、`category` 同类词（114 条，学校周边 + 时间整族）。图上三档分别是绿 / 青绿 / 雾蓝，侧栏 chip 带"换""类"小角标，图例也拆成"近义（可互换）· 阅读替换 · 同类词"。
- 时间族连成一张网：`year / month / week / day / hour / minute / time / date / period / term / era / century / decade / season / age / moment / morning / afternoon / evening / night` 两两相邻的挂 3~10 条，`year` 一圈是 `month / day / decade / century / period / season / time / week / date / age`，`day` 一圈是 `year / month / week / date / morning / night / time / hour`。
- 顺手清掉的串义：`week` 释义录成了"周末"（`weekend` 才是周末，已改"周、星期"，并断开 `week → weekend`）；`time → consume`（"消磨时间"的动词义）、`minute → marginal`（"微小"的形容词义）、`term → item / word`、`education → educate` 都是词性不同或义项不同，删掉。
- 编辑保存不会冲掉标注：`_replace_children()` 重建义项前先把旧的 `(syn_word → kind)` 记下来，前端表单不传 `kind` 时按旧值回填，否则点一次"保存"就会把替换/同类全刷成严格同义。
- 搭配（`word_collocations`）仍是 91 条 / 45 个词，没有自动生成——搭配得靠语料或人工，按释义推不出来，留作后续手填。这 91 条现在**全部挂到了义项上**（原本 31 条 `sense_id` 为空，图上只能悬在中心）：`Mediterranean climate → 地中海的`、`in the absence of → 缺乏`、`trip over → 绊倒`、`native speaker → 说某种语言的人` 之类逐条按释义对过。

### 义项级近义：按中文语义簇自动配

上一条补全只解决"这个词有没有近义"，没解决"**这个义项**有没有近义"。`word_synonyms` 是当年按英文词条从朗文抓的，只覆盖抓下来的那个义项；后来手补的义项（`fashion` 的②「制定」）就一支空白。全库 5,782 个义项里 2,217 个一支近义都没有，而且 `syn_meaning` 里一条写「制定」的都没有——按字面查根本查不到。

- **做法**：新建 `data/zh_syn_clusters.json`，把同一个意思的几种中文说法编成一组（`制定 / 制订 / 拟定 / 规划 / 起草 / 规定 / 确立…`），两条例项的释义落在同一组就判为近义。这样 `fashion「制定」` 能连上 `formulate「规划、制订」`、`draft「起草」`、`regulation「规定」`——这三个词跟 `fashion` 字面上毫无关系。
- **一套规则两处用**：切词、括号剥离、变形词判断都收进根目录的 `zh_syn.py`，`tools/build_sense_syn.py`（离线批量写库，`--dry/--write/--only-empty/--limit`）和 `GET /api/sense-suggest`（编辑时现查）共用同一份，不会两边跑偏。
- **结果**：补 354 条、覆盖 90 个义项，近义 9,265 → 9,583。`trip`②「绊倒」挂上 `stumble`，③「过失」挂上 `error / mistake / fault`，`complex`③ 情结、`give up`②认输/⑤供出/⑦鼓掌也都各自连上了。
- **修掉六类"近亲不同义"**（这批是簇表自己的错，不改就会顺着簇传染）：`责备` 与 `控告/弹劾` 拆开（否则 `impeachment` 连 `blame`）、`主权` 与 `自治` 拆开、`让出（物）` 与 `让步（态度）` 拆开、`经典（名词）` 与 `古典（形容词）` 拆开、`情结` 组里删掉 `情绪`（否则 `complex` 连 `mood`）、`善于交际的人` 组里删掉 `交际`（否则 `diplomat` 连 `social`）。筛出来的 13 条错配已从库里删掉。
- **剩下的 2,133 个空义项不再硬凑**：其中 2,112 个是首义项的具体名词（`deer` 鹿、`seat` 座位、`postage` 邮费、`molecule` 分子），本来就没有同义说法；非首义项只剩 21 个，逐条看过——`absolute`②专制、`greedy`②贪吃、`onion`②多层事物、`wobble`②③英文释义、`give up`④腾出时间 这类，词库里确实找不到对等的第二词，空着比硬配准。
- **编辑弹窗两个入口**：义项行头「匹配近义」（只配这一支）、近义区标题「按释义全部匹配」（整词一次配完），都是"能补几条补几条、已有的不重复"，保存后图上立刻出现绿色节点，不重复也能提示"已经齐了"。
- **加了义项也能自动接上**：以后任何词新加一个义项，填完释义点一下「匹配近义」，就走同一套簇表现查——不用再回来改代码或跑脚本。

### 一条关系两边都会出现（加一边自动补另一边）

近义、同类、阅读替换这几类关系都存在 `word_synonyms` 里，方向是「谁写的算谁」。早期只在 A 上加 B，B 那边只有靠 `inbound` 查出来的「反向近义」（粉色节点）——能看见，但改不了，也容易被当成"没加上"。现在统一成写入时双向落库：

- `app.py` 的 `_mirror_synonym()`：写 A → B 时顺手补一条 B → A，挂在 B 的第一个义项上，`kind` 一起带过去（同义 / 同类 / 替换不会被冲成同义）；已经存在就不重复写。
- `_unmirror_synonym()`：删一条就删对面那条，不留半边。编辑弹窗「保存」时也是比对前后两份近义表，只给**这次真正删掉**的那些做反删，不会误伤别的词。
- `_ensure_sense()`：只写了「单词 + 中文释义」、没填义项的词以前是"图上只剩形近"（关系写进了库，却没有义项节点可挂）。保存时用主表释义补第 1 个义项，词级近义 / 搭配统一挂到它下面——`neural` 就是修这个时补全的（音标 `/ˈnjʊərəl/`、义项「神经的；神经系统的」、近义 `nerve`，两边同时可见）。
- 形近词本来就是「组」结构（`similar_words` 一个 `group_id` 共享），一边加人全组都看得到，不需要额外镜像。

顺手给顶栏加了「上一步 / 下一步」两个按钮（`goBack()` / `goForward()`，Alt + ← / → 同效）：改错了能顺着浏览轨迹退回去，不用自己回忆刚才在哪个界面。`#/atlas/<词>`、`#/word/<id>` 这种深链接一样进历史。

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

### 一个词只有一个点：suspend 按手写表补齐

`suspend` 的词群图原本只有两个点——中心词和一个「暂停」义项，义项上只挂 `pause`，底下孤零零一个「＋ 补关系」。「词根 `pend` 是悬挂，可我只给了暂停」，手写那张表把该有的关系写全了：

```
suspend  挂--悬挂--搁置
≫ sus- 下面 = sub | sustain 支撑、忍受、忍耐 / suspect 怀疑
暂停，中止 --- 延期，延缓 = defer = postpone = delay
```

`tools/add_suspend_family.py` 照着这张表补了五样，图上点从 3 个变成 13 个：

- **补第二个义项「悬挂；吊」**：词根 `pend` 本来就是悬挂，一个词有两个义项才画得出两根枝
- **「暂停」义项下补 `defer` / `postpone` / `delay`**：手写那串"延期，延缓"，跟阅读替换「延迟」组里的四条对得上
- **「悬挂」义项下补 `hang`**
- **新建前缀 `sus-`（在下，次，`sub` 的变体）**，挂 `suspend` / `sustain` / `suspect` 三个词，词根词缀页里多一张 3 词的前缀卡
- **`sustain` / `suspect` 以「同类词」身份进图**：图例里没有"词根"这种节点，雾蓝的同类词是唯一画得出来的位置，侧栏标的是"同 sus- 前缀"

脚本幂等（义项按中文判重、近义按 `(word_id, syn_word)` 判重、词缀按 `affix` 判重），重复跑不会写第二条。

同一张手写表的下一行是 `suspect`，拆的是同一个前缀：

```
suspect  /səˈspekt/  v. 猜想，推测
≫ sus- 下面   spect- 看
≫ suspicious = skeptical = doubtful
≫ spect- 看：inspect 调查  spectator 观众  spectacles 眼镜  spectacular 壮观的
            prospect 前景，愿景  perspective 观点，视角  retrospect 回顾
```

`tools/add_suspect_family.py` 做了四件事：

- **义项「怀疑」改成「怀疑；猜想」**，跟手写的"猜想，推测"对上（义项 id 不变，原有的四条近义不会跟着动）
- **近义补 `suspicious` / `doubtful`**（`skeptical` 本来就有），顺手删掉 `sceptical`——它和 `skeptical` 是同一个词的英式/美式两种写法，一个义项下挂两条没有意义
- **`inspect` / `spectator` / `spectacles` / `spectacular` / `prospect` / `perspective` / `retrospect` 以同类词进图**，侧栏标「同 spect- 词根」，跟 `suspend` 那张图一个套路
- **补两个词条**：`doubtful`（怀疑的；不确定的）、`spectacles`（眼镜），后者同时挂上 `spect` 词根

**顺带把义项下的节点上限从 8 抬到 12**（跨度 90° → 110°）。原因是这张图原来 6 条近义 + 7 个同类 = 13 个位置，只画得下 8 个，`spectator`、`spectacles`、`spectacular` 三个根本露不出来——数据连着、图上却看不见，等于白连。抬到 12 之后 `suspect` 图上是 18 个点，7 个 spect 词全在；拿全库近义最多的 `matter`（16 条）复核过，12 个节点仍是交错两圈，字不叠。

### 一组四个词的互相关联：develop / cultivate / raise / promote

手写笔记是一行斜线分隔的同义串，意思是"培养、促进、提高"：

```
develop / cultivate / raise / promote
```

这四个词原来各连各的：`develop` 只挂了 `encourage` / `evolve`，`cultivate` 在"耕作"这一摊里跟 `plough` / `farm` 混，`raise` 停在"举起、提出"，`promote` 全是 `facilitate` / `spur` 这类"促进"。彼此一条边都没有。

`tools/add_develop_family.py` 把十二个方向补齐（四个词互相都是邻居），难点是**它们没有公共义项**，所以按义项各自挂：

- `develop` 挂到「发展」、`cultivate` 挂到「耕作、培养」、`promote` 挂到「促进」
- **`raise` 新开义项 2「提高；培养」**——它原来的「举起、提出」是手部动作，把 `cultivate` 硬塞进去，图上就变成"举起的近义词是培养"，说不通。新义项的 `pos` 沿用 `develop` 的「变化、发展与趋势」

现在 `develop` 图上 10 点 / 9 边（5 条绿：cultivate、encourage、evolve、promote、raise），`raise` 图上 21 点 / 20 边、两个义项各挂一簇（举起 4 条、提高 3 条）。

顺手清了一条错边：`develop → making`。`making` 是名词（制造业、要素），它的 `syn_meaning` 是一整串名词释义，明显是自动匹配时拿释义文本去撞词塞错的；正反两个方向都删掉，否则正向删了、图上还会以「反向近义」的粉色节点冒出来。同类的还有 `encourage` / `element` / `evolve` / `arise` 指向 `making` 的几条，属于同一批自动匹配的产物，尚未清理。

### 话题网络：第 5 类关系（同主题）

词群图前面四层关系都要求"两个词在字面上真有关联"：义项是这个词自己的，近义是同义，搭配是固定说法，形近是拼写像。但读一篇讲碳排放交易的文章，`emission`、`allowance`、`tariff`、`deficit` 彼此既不同义也不形近，却总在同一类文章里扎堆出现——缺的正是"按文章题材"这一层，也就是图上橙色的第 5 类关系。

- **数据怎么来**：词库本来就有 129 个语义小类（`pos` 字段，如「农业、种植与畜牧」「健康、疾病与医疗」）。`tools/build_themes.py` 把小类归并成 8 个考研话题，再对跨话题的职业词单独补一条副主题（`president` 属人物与传记 + 政治与外交，`doctor` 属人物 + 医学），一个词最多挂两个话题，库内存成 `金融与经济,政治与外交` 这种形式。
- **十六个话题**：人物与传记 478、社会与发展 465、科技与人工智能 364、旅游与文化 355、人文与社会思想 330、医学与健康 243、政治与外交 236、金融与经济 189，再加从「天文与自然」拆出来的八类——地理与地貌 75、动物与昆虫 69、农业与畜牧 52、天气与气候 44、生态与环境 43、植物与植被 34、光与火 31、天文与宇宙 21；去重后 **2,930 / 5,697 词（51%）**，99 个词跨两个话题，剩下 2,767 个是通用动词、副词、介词、数词——它们不属于任何题材，硬打标签会让每个话题都变成半座词库，所以留空。
- **为什么把「天文与自然」拆开**：原来这一个话题装了 369 词，天文、地理、天气、动植物、农业、生态全挤在一页，滚半天找不到词，也不符合"一个话题=一种文章题材"。而这 8 个语义小类本来就在词库里分好了，只是都被归到同一个话题名下，所以直接按词提成 8 个独立话题。拆的时候不用 `pos` 映射：`pos` 是粗粒度的（「天文、地理与宇宙」里既有 `star` 也有 `river`，「生物、动物与植物」里既有 `tiger` 也有 `tree`），改为在 `NATURE_THEME` 里逐词指定，脚本自带两条自查——同一个词被分进两个话题直接报错退出，原 8 个 `pos` 下有任何词没被接住也报错退出。
- **图上怎么画**：话题作为橙色虚线枢纽固定在画布左侧外圈（`#ff9f43`，比近义节点大一号），一个词挂两个话题就上下排两个；点它进 `#/theme/<话题>`。侧栏多一块「同主题 · 第 5 类关系」，上面是话题名（带该话题总词数），下面是 14 个同话题词，可以直接跳过去。
- **14 个词怎么挑**：先给"同一个语义小类"的词（`yield` 先看到 `harvester`、`manure`、`ranch`、`pesticide`、`livestock`、`irrigation`、`plow`、`fertilizer`……），凑不满 14 个再用同话题的高频词补。这样点 `yield` 看到的是农业词，而不是话题里频次最高的 `world`、`water`。
- **话题词表页**（`#/theme/<话题>`）按字母序列出该话题全部词（单词类页面统一字母序，方便按首字母找），带本地筛选框（可搜拼写、中文释义、词性），点任意词进它自己的词群图。
- **话题可以自己改**：编辑弹窗（`#/edit/<id>`）里有一排「话题分类」按钮，16 个话题按**拼音首字母** A→Z 排（地理与地貌 D、动物与昆虫 D、光与火 G、金融与经济 J、科技与人工智能 K、旅游与文化 L、农业与畜牧 N、人文与社会思想 R、人物与传记 R、社会与发展 S、生态与环境 S、天气与气候 T、天文与宇宙 T、医学与健康 Y、政治与外交 Z、植物与植被 Z），可以多选，一个都不选就是不打题材标签。后端 `POST/PUT /api/word` 收 `themes` 数组，只认库内已有的话题名——打错一个字不会凭空多出一张只有 1 个词的话题卡；`themes` 不传表示"不动这个话题"，传 `[]` 表示"清空"。
- **手工改的不会被重算冲掉**：`build_themes.py` 每次跑都要先把全表 `theme` 清空再重算，所以用户亲手改过的词会同时记进 `theme_overrides` 表，脚本最后一步按这张表回填。只在真的改了话题时才写这条记录（弹窗打开没动、直接点保存，不算改）。
- **侧栏的词按字母序排**：同话题的 14 个词、形近 / 反向近义列表，都是后端按相关度挑好、前端再按字母序排一遍——挑得准，找起来也顺。词群图上的分支位置不受影响（还按形近组内顺序画）。
- **`pos` 字段是「语义小类」不是词性**：词库的 `pos` 存的是 129 个语义小类（「水、海洋与河流」「生物、动物与植物」），只有 34 个词是真的词性缩写。所以全站展示走 `shortPos()`：只认 `n. / v. / adj. / adv.` 这类英文缩写，中文小类一律不显示；编辑弹窗里那一格留空时，保存会原样保留原来的语义小类，不会把一个词的话题映射弄丢。
- **补了 27 个话题核心词**：做完标签发现一批词根本不在库——`emission`、`ecosystem`、`extinction`、`sustainable`、`renewable`、`referendum`、`impeachment`、`sovereignty`、`pandemic`、`encryption`、`sensor`、`neural`、`merger`、`bankruptcy`、`cuisine`、`itinerary`、`souvenir`、`landmark`、`tourism` 等。`tools/add_theme_words.py` 走朗文接口补进来，`tools/fix_theme_meanings.py` 把英英释义换成中文、删掉用不上的边缘义项（`server` 的"分餐勺""发球者"），并把 `pos` 换成词库自己的语义小类——否则它们在图上是 `noun`，同主题推荐也匹配不到 `pollution` 这类词。现在全库 5,809 条义项没有一条是纯英文。
- **三遍校验**：① 拆出来的 8 个话题逐个过词表，看有没有放错门的（`bug` 落了、`cow` 落了这种漏项由脚本自查抓出 3 个）；② 16 个话题的 `/api/themes` 计数、`/api/theme` 计数、库内 `LIKE` 计数三者对齐，8 个新话题的接口返回逐条断言字母序；③ 和拆分前的备份库逐词 diff，确认只有「天文与自然」这个标签消失、8 个新标签出现，其他话题唯一的变化是 `bored` 补上了「人物与传记」（它是后来新增的词，之前一直没打标签）。

## 作文句式（第 6 层关系：写作用得上）

词、义项、近义、搭配、词根、形近、话题——前五层都是"认词"，第六层解决"用词"：写作文时手边得有现成的骨架句，不然知道 `appreciate` 也想不出 `I would appreciate it if…`。

- **七个分类，按写作时的取用顺序排**：开篇、列举递进、转折对比、归纳收尾、书信套语、书信动词、高频词块。分类内部按**字母序**，和全站其它词列表一致；页面顶部有本地筛选框（可搜句式、中文、备注、例句），不翻页，直接滚。
- **每条记什么**：句式本身、中文、例句、例句翻译、一条用法备注（如"书信结尾，比上一句更正式"）。
- **词标签是自动挂的**：保存时把句式和例句拆成单词，跟 `words` 表比对，命中的拼成 `words` 列；页面上这些拼写变成可点的小标签，点进该词的词群图。过滤掉 `you / that / will / our` 这类功能词（`WRITING_STOP`，和 `tools/import_writing.py` 共用同一份），一条最多留 6 个——挂十几个反而没法看。
- **和单词表不是外键关系**：一句里可能一个库内词都没有（`and so on`、`Yours truly,`），硬建外键就写不进去。所以 `words` 只存拼写，词被删了标签只是不再可点，不会连带删掉句式。
- **增删改查都通**：`GET /api/writing`（按分类分组）、`POST /api/writing`、`PUT /api/writing/<id>`、`DELETE /api/writing/<id>`；分类只认那七个（打错字会被后端挡回来，不会多出一个只有一条的空分类）。页面右上「+ 新建句式」，每条右侧铅笔改、垃圾桶删。
- **数据从哪来**：`tools/import_writing.py`，29 条，从手写笔记整理——书信和议论文的结构句一页、高频词块一页。脚本可重复跑（先清空再插），`words` 列每次重新比对，改了词库不用手改数据。

## 单词发音（英音 / 美音）

音标右边多了两个小按钮，点一下就读：`GET /api/audio/<word>?accent=uk|us`。

- **音源**：有道词典的发音接口（`dict.youdao.com/dictvoice`，英音 `type=1`、美音 `type=2`）。真人库 + 合成混着来，背单词够用，不用自己搭 TTS。
- **落盘缓存**：第一次点某个词才去取，存 `data/audio/<accent>/<word>.mp3`；有道有些词条回的是 wav，按文件头 `RIFF` 判断，存成 `.wav` 并用 `audio/wav` 发出去。之后直接发本地文件，`Cache-Control: max-age=30 天`，点过的词断网也能听。
- **取不到就兜底**：接口 404 或 `<audio>` 触发 error 时，退回浏览器自带的 `speechSynthesis`（`en-US`、0.9 倍速），保证点了不会毫无反应。
- **短语也能读**：`trade-off`、`not only ... but also` 这类同样走这个接口，空格照常转义，缓存文件名把非字母数字换成下划线。
- **铺在哪**：① 词条详情抽屉的音标右侧（「英」「美」两个按钮）；② 词群图右侧面板的词条头（`suspend /sə'spend/ 🔊英 🔊美 · 考研`）；③ 词库 / 我的单词本表格每行音标后面（一个迷你图标，点击只发音、不会顺带打开词条）。**没加的两处**：阅读替换列表（一排十几个词，逐词加喇叭会挤成一团）、训练场题干（发音等于把答案念出来）。

## 阅读替换（第 7 层关系：一个意思有几种说法）

话题回答"文章讲什么"（动物、植物、自然），这一层回答"同一个意思文章会换成什么说法"——阅读题的正确选项基本都在这里换词，写作时反过来查同义词。

- **为什么单开一层，不塞进话题**：话题是题材维度，替换是语义维度；而且话题由 `build_themes.py` 批量重算，手抄的表混进去会被重跑冲掉。所以单独建 `reading_synonyms` 表，独立页面 `#/syn`。
- **分组是中文义项**：关键、合并、合适、积极、坚持、坚强、明智、权衡、收获、危急、严重（写作「危急、严重」）、遭受、中心、重视、重要、主要，再加上第二批手写笔记拆出来的上升、飙升、显著、增加、巨大、提升、加速、大量、神圣、得到、强调、优势、主导、前程、起作用，第三批贬义三页拆出来的缺点、困惑、阻碍、倒塌、轻微、劣势、拒绝、下降、延迟、暂停、紧张、批评、剧烈、垃圾、麻木、敌对、歧视，再加上第四批中性五页拆出来的雇佣、依赖、消息、植物、产量、最后、花费、吸引、义务、会议、诗词、时期、之前、揭露、揭示、处理、概念、精确、容忍、组成、构成、标准、预测、景、记录日记、紧、绷紧、紧张、紧迫、保持、保存、性格、特征、部署、普通、行为、走廊、清晰、领域、机会、抓紧、取消撤回、感知、环境、委员会、国会、容量、能力、机构、设备、货物、公司，加上第五批连词页的此外、许多、不但…而且、可能、结果、结束、含义、彻底，再加上补录那页（跟连词页一起拿到、图后到）拆出的普遍、不得不、几乎不、认为，共 109 组 786 条。按拼音排（和后端顺序无关），组内按英文字母序。
- **语气是独立的一维（`tone`）**：褒 / 中 / 贬 / 连（连词），空表示还没定。页面上是一排筛选按钮，数字按全量算，切换只换高亮——否则一切换数字就跟着变，看不出还剩多少。语气不跟组绑定：大多数组整组同语气，但「前程」里 `gloom`（暗淡、萧条）跟 `flourish` / `thrive` / `bloom` 意思相反，单独标了「贬」，筛选「褒义」时它不会混进来。当前分布 褒 210 / 中 377 / 贬 143 / 连 56。「权衡」「中心」「主要」三组整体算褒义——`assess`、`balance`、`chief`、`focus` 这些词单看是中性，但在替换表里都是往好里说（"主要优点""核心竞争力"），按整组同语气的口径归了褒。
- **一个词可以在多组里各挂一条**：`fall` 既是「倒塌」也是「下降」，`decline` 既是「拒绝」也是「下降」，`refuse` 既是「拒绝」也是「垃圾」（名词），`acute` 既「危急、严重」也「剧烈」。这种是真多义，不合并，靠中文释义互相区分、备注里互指另一组；同一组内绝不出现重复词。
- **分组按语义轴切，不按中文词面**：坏/好是价值判断轴，危急/严重是程度轴，重要/关键/主要都走重要性轴但落点不同（重要性、决定性要素、首要程度），重视整组是动词。抄写时按中文"归到看起来像的那组"最容易出错，所以每组只放同一根轴上的词——`crucial` / `essential` / `vital` 因此从「重视」挪到了「重要」，`essence` 挪到「中心」，`merge` 从「收获」拆出「合并」，`balance` 从「重视」拆出「权衡」，`suffer` 从「坚强」拆出「遭受」。
- **一条记什么**：中文义项、英文词/短语、在这个义项下的中文、备注（用法限制或"存疑"标记）。
- **`word_id` 是外键**：词库里收了这个词就自动挂上（786 条里 749 条挂上），页面上点它进词群图；没挂上的 37 条全是短语（`go up`、`step up`、`play a role in`、`a great deal of`、`come down`、`give way`、`put off`、`look down upon`）或词库只收了另一种拼写的（`center` / `centre`、`meaningful`、`strategic`），点了复制原文。词被删时 `ON DELETE SET NULL`，条目不会跟着消失。
- **替换表里点不进去的，分两批查清**（`tools/add_reading_words.py`）：786 条里原本 46 条 `word_id` 为空，逐条查完只有 9 个是真单词、词库漏收 —— 补了 8 个词条：`center`（库里只有英式 `centre`）、`favourable`（库里只有美式 `favorable`）、`meaningful`、`primarily`、`strategic`、`upside`、`trade-off`（连字符词，跟 `grown-up` / `so-called` 一样单独建条）、`UN`（手写页写作 `UNA`，按正确缩写入库、备注留手写原文）；第 9 个 `bought` 是 `buy` 的过去式，按"手写是变形就按原形收"的口径把条目改成 `buy` 挂到已有词条，不再多建一个过去式词条。补完挂上 740 → 749 条，剩下的 37 条全是短语（`go up`、`put off`、`a host of`…），词库本来就不建短语词条。
- **手写笔记里词库缺的词，单独补进去**：五批手写一共补了 53 个实词（`markedly`、`dramatically`、`drastically`、`sharply`、`considerably`、`widen`、`expedite`、`hasten`、`heavenly`、`dominance`、`ascendency`、`futurity`、`gloom`、`consequential`、`honour`；`disadvantage`、`faultless`、`weakness`、`crumble`、`inferiority`、`suspension`、`stolidity`、`competitor`、`belittle`、`sexist`；`latest`、`charming`、`magnetise`、`commitment`、`qualified`、`rhyme`、`honeymoon`、`treatment`、`rigor`、`surgical`、`fabrication`、`perception`、`projection`、`stabilize`、`conserve`、`streak`、`individualism`、`hallway`、`conceptive`、`perceptive`、`tablespoon`、`establishment`、`organization`、`ware`、`cooperation`；`equally`、`furthermore`、`downright`），都带音标、词性、例句，`tools/add_hand_words.py` 一次写完，脚本幂等，重跑只跳过。
- **手写是复数就按单数收**：`powers` / `strengths` / `criteria` / `surrounding` 这四个，词库里已经有 `power` / `strength` / `criterion` / `surroundings`，所以条目按单数或正确形式录，备注里写「手写作 powers」这类，点得进词群图，也不会在库里多出四个复数词条。
- **同一页里的重复组只补缺的词**：第四批（中性）那五页里的「困惑」（puzzle / confuse / fog / embarrass / dizzy）五个词，第三批贬义里已经整组收过，所以没再开一组；「提升」页只写了 `promote`，它本来就在褒义「提升」组里，改备注为「手写注：提拔」；「暂停」页的 `pause` / `stop` / `suspend` / `break` 也已在贬义「暂停」组，只补了 `hold`、`halt`。
- **`pause` / `stop` / `suspend` / `break` 的语气两边打架**：第三批整页标贬时把这一组也归了贬，第四批整页标中时又归了中。目前按「先到先得」留在贬义组里没动，等确认后再决定整组挪不挪。
- **手写看不清的照收但写明存疑**：`beast`（「劣势」组）、`black`（「拒绝」组，动词义"抵制"）、`despite`（「歧视」组，其实是介词"尽管"）、`reserve`（「暂停」组，实为"保留"）、`intervene`（「阻碍」组，实为"干预"）备注里都标了存疑，没有硬掰。`drawdraw` 按 `drawback` 收。
- **第二批手写笔记里词库没有的 15 个实词已经补进词库**：`markedly`、`dramatically`、`drastically`、`sharply`、`considerably`、`widen`、`expedite`、`hasten`、`heavenly`、`dominance`、`ascendency`、`futurity`、`gloom`、`consequential`、`honour`，由 `tools/add_hand_words.py` 建词条 + 义项（都带音标、词性、例句），所以点进去有词群图，不会像以前那样点了没反应。短语不进词库。
- **一词多义两边挂，zh 各自限定**：`critical` 在「关键」写"关键的"、在「危急、严重」写"危急的"；`serious` 在「重要」写"重要的"、在「危急、严重」写"严重的"。两处备注互相指向，避免一条里塞两个义项。
- **义项不设白名单**：手抄的表随时会多一行（「危急」就是最后补的），所以只校验非空和长度，新建时用 datalist 既能在已有义项里挑，也能直接敲一个新的。
- **增删改查都通**：`GET /api/reading-syn`（按义项分组，带 `tones` 统计，支持 `?tone=褒` 过滤）、`POST /api/reading-syn`、`PUT /api/reading-syn/<id>`、`DELETE /api/reading-syn/<id>`。页面上鼠标移到词上出现铅笔，改义项 / 释义 / 备注 / 语气，删除也在那个弹窗里。
- **筛选只撞英文、中文义和组名，不撞备注**：备注里常写「见「某组」」，让它参与匹配的话，筛「危急」会把「关键」的 `critical` 一起拽出来。
- **贬义三页复查又补了 3 条**：「劣势」组漏了 `defeat`（失败；打败）；「延迟」组漏了 `suspend`（推迟；暂缓）和 `reserve`（推迟；保留，手写这条语义存疑）。后两个词在「暂停」组本来各有一条，等于同一个词挂两次、中文义各自限定，`fall` / `slide` / `decline` 早就是这种挂法。
- **数据从哪来**：`tools/import_reading_syn.py`，从手写笔记整理，可重复跑（先清空再插），`word_id` 每次重新比对词库。
- **新补的词进图会有枝**：手写笔记里词库原本没有的词（`honour`、`thorough`、`perception` 这一批）补成词条后，只有义项、没有近义，点开词群图是一个孤点。`tools/link_reading_syn.py` 专门给这类**一条边都没有**的词补近义枝：从它所在的替换组里挑度数最低的邻居，每词最多 4 条，义项取释义跟该条 `zh` 字重叠最多的那个，写进 `word_synonyms`（`kind='synonym'`）。只碰零边的词，已有近义关系一条不动，也不覆盖 `build_synonyms.py` 的结果。跑一次补了 625 条边、涉及 155 个词，图上孤立词从 162 个降到 7 个。
- **反义词不连**：`faultless`（「缺点」组，备注"反义"）、`impatient`（「容忍」组）是被手写顺手写进反义那一页的，接成近义就反了。脚本里有一份显式黑名单（`faultless` / `impatient` / `beast` / `despite` / `greet` / `through` / `smooth` / `black`，都是归错组的），命中就不当邻居 —— 只有备注里带"存疑"两个字不算问题，`headline`、`honour` 这种归类勉强但词义还能换的照连。
- **剩下的 7 个孤立词是预期的**：`well`（「大量」组里其余全是短语，没有词条可连）、`congress`（「国会」组只有它一个词）、加上面那 6 个黑名单词。

## 词形拆解（一个词里包着另一个词）

`end` 的形近里躺着 `legend` / `agenda` / `gender` —— 字面上都包着 `end`，语义上一分钱关系没有。这类词以前会被当成噪音剔掉，现在反过来保留下来：它们正好用来看单词是怎么拼出来的。

- **三档拆法**：`legend = leg + end`（两块都是独立的词）、`ending = end + ing`（词 + 词缀）、`agenda = ag + end + a`（剩下的字母块拆不开）。判定顺序是「先认后缀表 → 再看词库 → 最后认前缀」：`-able` `-ant` `-age` 这些同时也是独立单词，但放进长词里当后缀才是它该有的身份（`descend + ant`）；而 `in-` `re-` `un-` 自己成不了词，挖掉它们剩下的常是真词根（`independent = in + dependent`）。
- **两条降噪规则**：单字母的 `-y` 不算后缀（`tiny = tin + y`、`bully = bull + y` 全是字母撞的）；短词自己有 5 个字母以上、旁边只剩三个字母还正好是个词时判为拆不开（`friendship = friends + hip` 是短词挑得太长挑出来的假拆法，同一个词的 `friendship = friend + ship` 才是真的）。
- **不删，只摊开**：`data/contain_splits.json` 存 1,043 个短词 / 1,960 对包含关系，`tools/build_contain_split.py` 可重跑。`legend / agenda / gender` 一条都没剔。
- **三个入口**：`#/contain` 整页按短词字母序铺开，可按三档筛、按词搜；`#/similar` 搜任意词，第一块就是「拼写里包着它 / 被它包着」，拆法直接写在词后面；词群图的形近节点悬停出 `legend = leg + end`。词条抽屉的「形近词」区块也把音标换成了拆法 —— 拆法比读音更值得先看见。
- **能拆开不等于词源如此**：`manage = man + age` 字形成立，词源上不是（拉丁 `manus`）；`generate` 也不是 `gene + rate`。页面顶部写明了这条，三种颜色只描述字母怎么排。

## 词群图为什么不再叠字

近义关系补到 1.8 万条之后，`matter` 一个义项就能挂 50 多个近义词，图上原先「一个半径上一圈排开」的画法会把标签压成一团。现在按四类情况分别处理，都只改前端（`static/app.js` 的 `paintAtlas`）：

- **近义按两圈交错**：268 环文字朝下、300 环文字朝上，相邻词一内一外，靠垂直方向先错开一层；每束扇形的张角按义项数收窄（1 个 168°、2 个 104°、更多 `min(110, 360/n×0.7)`），扇形之间不再互相咬。只有两个义项时方位退到 -150°/-30°，相隔 120° 而不是 60°。
- **形近按标签宽度排**：形近词长度差得远（`count` 5 个字母、`consequential` 13 个），等角度排必然叠。改成先量每个标签的宽度，算它在 300 环上该占多少度，长词自动多占；图上一束最多画 4 个，多出来的收成一枚「＋N」，位置在两端里挑没冲突的那个。
- **同主题枢纽找空位**：橙色话题节点不再写死坐标，按 `YS×XS` 的候选表挑第一个不撞的位置（`_clashAt`）。
- **搭配簇间距按词长放大**：紫色短语最多 15 个字符（约 93px），角度间距从 22° 提到 30°，`at full capacity` 和 `the capacity to…` 这种并排的两条不再叠。

- **标签自动避让（最后一层保险）**：每个词的标签先试正下方，撞了点或撞了别的标签就绕节点转一圈，按 16 个方向 × 5 个距离找第一个空位；实在没有才取冲突最小的那个。这一层不依赖「猜得多准」——`_tw()` 估宽有误差也不会压字。

- **学习概览页底部那张小图也是同一套标准**：它不是同一个函数（`layout()` 专用于小图），所以单独补了三层：先把引力布局拉满画布；再把每个节点看成一个“圆 + 下方标签”的矩形，让矩形互斥 500 轮（矩形不重叠，标签就不会重叠）；最后再用 `placeLabelBoxes()` 给每条标签挑空位（压到别人的圆点也算扣分）。画布从 680×300 改为 700×348，容器高度 322 → 368px。

**怎么证明全库都不压字**：两个脚本。词群图用 `tools/atlas_overlap_audit.mjs`，学习概览页小图用 `tools/home_graph_audit.mjs`（`$env:CDP_PORT='9333'; $env:PASSES='3'; node tools\home_graph_audit.mjs`，它会整页重载三遍、每遍量所有标签与所有圆点的矩形交面积，现在三遍都是 0）。词群图那个如下。用 Edge 的 DevTools 端口把 6,912 个词逐个重画，量每个标签的 `getBoundingClientRect()` 和每个实心点的外框，两两求交，重叠面积 > 3px² 就记一笔。跑法：

```powershell
# 1. 起一个带调试端口的 Edge（headless）
Start-Process "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" `
  -ArgumentList '--headless=old','--disable-gpu','--remote-debugging-port=9333',"--user-data-dir=$env:TEMP\wn_audit",'http://127.0.0.1:5001/#/atlas/hold'
# 2. 跑体检（需要先 /demo 登录，profile 里登录态会带着）
$env:CDP_PORT='9333'; $env:OUT='audit.json'; node tools\atlas_overlap_audit.mjs
```

改造过程留了四份结果：`screenshots/audit-pass1.json`（改前 2,053 个词有重叠）→ `pass2`（811）→ `pass3`（758）→ `pass4`（591）→ `pass5`（1，且此时已换成按实心点算）→ `pass6/7/8` 连续三遍 **0 个词有重叠、0 个出错**；后面又加了两轮搭配束修正，改完继续跑 `pass9/10/11`，三遍仍然 **6,912 个词全 0 重叠、0 出错**。

### 搭配选「不指定」＝图上单独一束

编辑框里每条搭配都有一个「挂到哪个义项」的下拉，最后一项是 **「不指定（图上单独一束）」**。原先这个选项是失效的：`_replace_children()` 结尾会把“没有指定义项的近义 / 搭配”统一改挂到第 1 个义项，所以无论怎么选，保存后都会回到①，图上也就永远贴在义项旁边、连线从义项圆里穿过去。

现在这条口径拆成了两半：

- **近义**仍然强制挂第 1 个义项——图上没有“孤立的近义圈”，一万八千多条近义要是都留空会产生大量悬空节点。
- **搭配不再强制**，`sense_id` 为 NULL 就老实留 NULL。前端 `paintAtlas()` 遇到这种搭配会单独起一束：中心 →「搭配」枝节点（238 环的小圆点）→ 各条短语（300 环），短语之间按标签宽度算角距，方位在 `[150, 30, 205, -25, 125, 55, 170, 10, 190, -10]` 里按“不压义项射线、不占下方形近区、不压字、不被连线穿过”打分取最优，最多画 6 条。

搭配体检脚本 `tools/collo_bundle_audit.mjs`（读 `tools/_collo_words.json` 里 49 个有搭配的词，逐个重画后量连线是否穿过任何节点、有没有画漏、有自由搭配却没长搭配束），结果写 `screenshots/collo-audit.json`。首轮 7 个词有连线穿节点，靠三件事收到 0：planC 从“第一个不撞的位置”改成评分取最优、把中心大球也当障碍、以及在形近束 / 反向束落位之后再给搭配补一次修位。现在连跑三遍都是 **49/49 正常**。

### 「保存到数据库」按钮：点了等于改数据

“不指定被改回①”不是孤例。拿真按钮跑一遍就能发现：**什么都不改、只点一次保存，235 个抽样词里有 228 个的数据被悄悄改掉了**。一共四类：

1. **等级被写成「考研」**（187 个词）。弹窗里 `normalizeEdit()` 给空等级补了默认值「考研」，保存时又把默认值当成用户输入提交；后端 PUT 也拿「考研」当空值的兜底。两处都改掉，空就是空。
2. **近义的 meaning 被义项释义覆盖**（131 个词）。`normalizeEdit()` 里写的是 `meaning: s.meaning`（义项释义），不是 `x.meaning`（这条近义自己的释义），一保存就把「能力」改写成「能力；本领」。
3. **搭配例句译文被清空**（47 个词，全库 92 条译文曾全部处于“一保存就没”的状态）。弹窗根本没有 `example_zh` 输入框，payload 里也没带这个字段，后端只能写空串。现在搭配行多了「例句翻译」一栏，payload 也带上了。
4. **形近词凭空多出一组**（88 个词）。弹窗里列的是「手工组 + 按拼写补的」合集，一提交就全被当成手工成员写进组里；本来没有组的词还会当场新建一组。改成和话题分类一样的做法：**形近列表没动过就整个不提交**，后端 `_replace_similar(items=None)` 直接返回。

顺带修掉两处会让“改完又变回去”的坑：删义项后，下面近义 / 搭配存的“第几个义项”要整体往前挪一格（不然原本挂③的会指向不存在的义项，保存后掉回“不指定”）；义项编号按弹窗里第几行算，中间留空的义项被跳过时不再把后面义项的编号往前窜。近义下拉里也不再给「不指定」——图上没有孤立的近义圈，选了也会被挂回①，那种选项本身就是骗人的（搭配仍然保留，并且真的生效）。

两个体检脚本，都跑在库的副本上（`db.py` 支持 `WORDS_DB` 环境变量指向副本，另起一个 `PORT=5002` 的实例，真库不受影响）：

```powershell
# 1. 原样保存体检：开弹窗 → 不改 → 点「保存到数据库」→ 比对前后
$env:CDP_PORT='9334'; $env:PORT='5002'; $env:OUT='screenshots\save-audit.json'; node tools\edit_save_audit.mjs
# 2. 改一处 → 保存 → 复查（删义项、换归属、增删搭配、译文、近义下拉选项）
$env:CDP_PORT='9334'; $env:PORT='5002'; node tools\edit_change_audit.mjs
```

结果：原样保存体检 235 词连跑三遍 **0 处变动**，743 词大样本同样 **0 处变动**；改一处体检 12 项全过（搭配选不指定→NULL、挂回②、译文可改、近义下拉无不指定、删①后搭配挪到新①、增删搭配、加义项、原样保存不动任何字段）。过程数据在 `screenshots/save-audit-pass1.json`（改前 228 个词有问题）→ `pass2`（187）→ `pass3/4/5`（0），`save-audit-big1.json`，`save-change-audit.json`。

验收截图：`screenshots/155-atlas-handle-v2.png`（两义项退到 ±60）、`160-atlas-chief-v3.png`（话题枢纽让位）、`185b-count-v12.png` + `191-count-marked.png`（形近按宽度排、＋N 找空位）、`192-capacity-marked.png`（搭配簇）、`186/188` 两组批量抽样网格图、`212-through-freecollo.png` + `216-through-marked.png`（「不指定」的搭配自己成一束）、`213-room.png` / `214-subject.png` / `215-immune.png`（搭配不再穿节点）。

## 运行

```bat
:: 方式一：双击「打开词巢.bat」——固定 5001，已在跑就直接开页面
:: 方式二：双击 start.bat——端口 5000，自动开浏览器
:: 方式三：命令行
set PORT=5001
.venv\Scripts\python.exe run_server.py
```

浏览器打开 http://127.0.0.1:5001（或 5000）。配置可以写进 `.env`（模板 `.env.example`，真文件已被 git 忽略），启动时自动读取；也可以用环境变量覆盖。

跑测试：`.venv\Scripts\python.exe -m pytest` → **41 passed**。

## 目录结构

```
第一个项目——英语单词/
├── app.py                  # 后端入口：2,355 行，48 个路由（42 个 /api + 5 个页面/账号 + static）
│                           #   统一错误出口、安全响应头、写请求来源校验、登录限速
├── db.py                   # 建表 / 迁移 / 24 个索引 / WAL 连接（DB 路径可被 WORDS_DB 覆盖）
├── seed_data.py            # 种子数据（词缀、精讲词、演示账号）
├── seed_db.py              # 幂等入库（可重复执行，不重复写）
├── ldoce.py                # 朗文英英释义抓取 + 本地缓存
├── zh_syn.py               # 中文近义簇匹配（给义项推荐近义）
├── build_affix_links.py    # 预计算「词—词缀」关联
├── env_local.py            # 极简 .env 读取（不引入 python-dotenv）
├── run_server.py           # 本地启动（先读 .env，再起服务）
├── wsgi.py                 # gunicorn / 平台入口（bootstrap + application）
├── words.db                # SQLite：约 6.6k 词 / 18 张业务表 / WAL（16 MB）
├── requirements.txt        # 运行时依赖，锁到小版本
├── requirements-dev.txt    # 测试依赖（pytest）
├── requirements-deploy.txt # 部署依赖（gunicorn）
├── Dockerfile              # 单进程 4 线程 gunicorn + 健康检查
├── .dockerignore           # 构建时排除 .venv / 截图 / 语料
├── .env.example            # 环境变量模板（真 .env 被 git 忽略）
├── .gitattributes          # 换行归一 + 二进制标记（消掉 CRLF 警告）
├── .editorconfig           # 编辑器统一：UTF-8、LF、缩进（bat/ps1 用 CRLF）
├── LICENSE                 # MIT
├── pytest.ini              # 只收 tests/，不误收 tools/ 里的老脚本
├── start.bat / 打开词巢.bat # 两个启动器（5000 / 5001）
├── tests/                  # 41 条回归，全跑在 VACUUM INTO 出来的副本库上
│   ├── conftest.py         # 副本库夹具 + 已登录/未登录客户端
│   ├── test_api.py         # 概览、分页、详情、图谱、404/405 分流、错误页、CSV 导出
│   ├── test_search.py      # 中文释义 / 义项 / 替换 / 拼写纠错 / 鉴权
│   ├── test_security.py    # 响应头、Cookie、跨站写拦截、登录/注册限速、参数边界
│   ├── test_crud.py        # 单词 / 义项近义 / 单词本 / 句式 / 替换 / 话题 / 学习记录 写入闭环
│   ├── test_smoke.py       # 21 个只读 GET 全量冒烟（少一个 500 都能当场抓到）
│   └── test_env.py         # .env 读取规则 + .env 是否被忽略
├── docs/deploy.md          # 本机 / Docker / 免费平台 + 上线检查表 + 回滚与备份
├── docs/deploy-student.md  # 学生上云三条路线（0 元隧道 / 学生机 / 免费 PaaS 的坑）
├── templates/              # index.html（SPA 外壳）、base.html、login.html、register.html、error.html（404/405/500）
├── static/                 # app.js（3,954 行）、style.css（1,045 行）
├── screenshots/            # 401 张过程与验收截图
├── data/                   # 建库原始素材（形近词、考研词表、词库导出）
├── tools/                  # 一次性导入/清洗脚本 + backup_db.ps1（在线备份）+ install_backup_task.ps1（注册每日备份）
└── .github/workflows/ci.yml # push/PR：pytest + 构建镜像并在容器里探活
```

## 保存了却没生效的几处（2026-12-10 修）

形近词是「人工组 ∪ `data/spelling_neighbors.json` 自动补的拼写邻居」两处合并出来的。
在编辑弹窗里点 × 删掉 `work`，保存时只重写了人工组，条目确实从 `similar_words` 删掉了，
可下次加载拼写邻居又把它补回来——界面上就是「提示保存成功、词还在」。
现在加了一张 `similar_hidden(word_id, word)` 黑名单：这次被删掉的词记进去，加载时跳过；
同时对面那个词的形近里也把当前词摘掉，一次删两边都解开（`housework ↔ work` 就是这么做掉的）。
再把词加回去，黑名单自动移除。

同一个毛病的另一处是「等级」：`PUT /api/word` 以前把空字符串当成「表单没填」，
一律沿用旧值，所以把等级清空、点保存，回来还是「考研」。现在只有真的没传 `level`
这个字段才沿用，传了空串就是清空。

另外编辑弹窗里的 × 只从弹窗列表摘掉，要再点「保存到数据库」才落库，以前点完没有任何提示，
很容易以为已经删了；现在点 × 会提示「已移除 xxx，点保存到数据库才会真正删掉」。

体检脚本：`tools/edit_delete_audit.mjs`（删近义 / 搭配 / 义项 / 形近、加回形近、等级清空与回填、
音标、话题清空，共 11 项，跑副本库 5002）、`tools/_delword.mjs`（删除此词后义项/形近邻居不留残）。

## 面试讲点

1. **慢在哪**：先用 `curl` 计时定位到 `/api/words` 7.18 秒、5.94 MB，读代码发现 `_word_dict()` 对每个词查 3 次子表 → 1.7 万次 SQL。改造后分页 24 条 **9.8 ms / 4.4 KB**（见上面实测基线），是**先量化再优化**的过程，不是凭感觉改。
2. **为什么不用 ORM / 不上 Vue**：数据是"一词多义 + 一义多词"的多层结构，手写 SQL 更好控制 `IN` 批量取数和索引；前端只有 15 个视图，原生 fetch + hash 路由足够，还能少 200 KB 打包体积。
3. **一致性**：外键 + `ON DELETE CASCADE` 之外，删除接口里显式再删子表（双保险）；单词本、学习流水都用唯一索引避免重复写入。
4. **可迁移**：数据访问集中在 `db.py`，换 MySQL 只需替换连接串与占位符。

### susceptible / vulnerable / subject：一条阅读改写串连成一族

真题原句 `are susceptible to emotional changes = be vulnerable to = be subject to`（易遭受情感的改变）。
三个词原本各说各的：`susceptible` 只有「易受感染的」、`vulnerable` 只连了 `fragile`、`subject` 只有「科目」。
`tools/link_vulnerable_family.py` 做了四件事（幂等，可重复跑）：
`susceptible` 义项补成「易受…影响的；易受感染的」；给 `subject` 补第 2 义项「易受…影响的；易遭受…的（be subject to）」
（第 1 义项「科目」原样保留）；三个义项两两写成双向近义；各自挂 `be + adj + to` 搭配。
补完：近义 10,223 → 10,229，义项 5,847 → 5,848。

### 全库自查：把「写了但看不见 / 只连了一边」的关系补齐

`tools/audit_relations.py` 只读扫描 7 类问题，`tools/backfill_mirror_syn.py` 负责补反向，
`tools/fill_phonetic_youdao.py` 补音标，`tools/fix_sense_text_phonetic.py` 修义项译文。这一轮的结果：

- 无义项的词 0、`sense_id` 为空的孤儿行 0、纯英文义项 0、空音标 0；
- 近义只连一边：691 条全部补成双向（对面优先按汉字重合挑义项，不是硬挂第一个），
  近义 10,229 → 10,920；剩 5 条 `xxx → making` 是早先导入的脏边，暂缓；
- 1,195 条近义的对面词不在词库（848 单词 + 301 词组），这部分还没收，先记账；
- 音标：67 个空音标的词用有道 jsonapi 补 57 个、朗文补 6 个、手填 4 个，全库不再有空音标。

### 小喇叭铺到全站

`spkSpan()` + document 上的捕获监听器（span 版小喇叭，不会误触发整块的跳转）：
阅读替换每个词块、形近词每组每个词、话题词群每张卡、词根词缀每个词卡、作文句式的词标签。
加上原来的词条抽屉（英/美）、词群图侧栏（英/美）、单词本表格行，凡是出现单词的地方都能点读。

### 把「指向了但没收录」的词批量收回来

`tools/import_missing_syn_words.py`：从有道 `jsonapi` 取音标 + 中文释义，把 1,149 个死链里
**840 个单个单词**收进词库（收 839 个，`keepdoing` 这种残词跳过），每个词同时建第 1 个义项；
带空格的 301 个词组（`build up`、`lead to`）不按词条收，留给搭配。
随后 `backfill_mirror_syn.py` 又补 878 条反向，近义 10,920 → 11,798；`words` 5,744 → 6,591，
`word_senses` 5,848 → 6,695。形近索引重算：4,725 词 / 20,036 条邻居 / 单向 0。
音标：新词里 13 个复合词、复数（`snowflakes`、`hearing-impaired`）有道查不到，手工补；
有道给出两套读音（`/xx/; /yy/`）的 70 个词统一只留第一套，词条头不再折行。

### 阅读替换那 786 条，也从表里搬到了词群图上

「阅读替换」页原来只是张对照表：中文义项 → 同一义下的几种说法，786 条、109 组。
表里有的关系，点进词群图是看不见的 —— 图上只认 `word_synonyms`。

`tools/import_reading_syn_edges.py` 把这张表逐条落成 `kind='replace'` 的边：同一组里两两相连、
双向各写一条，只连「两条中文义汉字重合 ≥2 或一方包含另一方」的组合（否则 `adhere ↔ support`
这种只共用「持」字的也会被连上）。预演 2,364 条太松，收紧后写入 **1,126 条**，
`kind='replace'` 20 → 1,146，近义总量 11,798 → 12,904，全部成对（缺反向 0 条）。

落图后暴露一个真问题：边挂到了不相干的义项上。典型是 `black` —— 它只有义项「黑色的」，
却被挂上 deny / refuse / reject / decline 四个「拒绝」的意思，图上看着莫名其妙。
`tools/fix_replace_sense.py` 负责收口：某个词的义项和这条中文义汉字完全对不上，就按中文义聚类
（`big` 的 5 条边「至关重要的／重要的／重要性」合并成 1 个「重要的」，不会补出 5 个近义义项），
补成新义项再把边挪过去。实跑补 **131 个义项、345 条边**，`black` 现在有两个义项：
①黑色的（空）②拒绝（4 条「换」）。

一个词同时对上好几个中文义（`material` 既属「重大的」组又属「重要性」组）时，只把最大的一组单独立义项，
剩下的留在原义项下 —— 一个词该拆几个义项是编书的事，机器猜不准，宁可少拆。
另外 4 个词（`UN`、`impatient`、`must`、`smooth`）在阅读替换里自成一组、没有任何伙伴，
没有可靠的同义词可接，保持单独一个节点；`well ↔ quite`、`congress ↔ parliament`、
`greet ↔ welcome` 三对语义确定，用 `tools/link_blank_group_words.py` 接上了（顺带把
`parliament` 被写错的释义「原谅、国会」改成「议会；国会」）。

### 把「被引用但没进词巢」的词组全收进来

「阅读替换」里有一批短语（`attach importance to`、`pay attention to`、`a great deal of`、
`build up`、`give way`…）一直只是表里的一行文字：`reading_synonyms.word_id` 是空的，
`word_synonyms` 里 302 条关系指向它们也点不动，词群图上根本没有这些节点。

`tools/import_phrases.py` 把它们收成正式词条：**336 个短语**，每个建词条 + 第 1 个义项
（释义取它在这张表里的中文义），`source='phrase'` 标记；随后
`reading_synonyms.word_id` 全部回填（空 0 条），同组两两补 684 条替换边，
`word_synonyms` 里原来单向指向短语的 322 条补上反向边 —— 现在点短语和点普通单词一样，
进它自己的词群图，音标、英/美发音、义项、替换关系都在。

音标分三步补齐：有道 `jsonapi` 直接给 277 个；拼不出来的用库里每个单词的音标拼
（`ingredients` 缺就试去 s / ies→y，`a`/`an`/`etc` 按虚词处理），又补 56 个；
最后 3 个（`a ten-pence`、`the girls`、`cannot but`）手填。顺手把 netem2024 那批
`/ðə/; /ði/; /ðiː/` 多读音统一成第一套（121 个单词、全部词组重拼），全库音标带分号 0、空音标 0。

同组关系从「汉字重合 ≥2 才连」放宽成「同一组一律连」：`cat` 本身就是中文义，
`a great deal of` 和 `lots of` 这种本来同义，不该因为一个汉字都不重合就断开。
这一步补 4,464 条替换边，替换边总计 6,294；新边再跑一次 `fix_replace_sense.py` 对齐义项。

收进来的短语里少数名字原样来自对照表（`smoke etc`、`a short`、`at high` 这种半句），
没改 —— 改了会跟已有的 `smoke` 撞名，等你看到具体哪条要拆再说。
