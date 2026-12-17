# 接口清单（由 `tools/dump_routes.py` 生成，勿手改）

共 48 条路由；`/api/*` 共 42 条（其中写方法 18 条）。

| 方法 | 路径 | 处理函数 | 鉴权 | 说明 |
| --- | --- | --- | --- | --- |
| GET | `/` | `index` | 登录 | 首页（SPA 外壳） |
| GET | `/api/affix/<int:aid>` | `api_affix` | 登录 | 词缀详情：例词分页 |
| GET | `/api/affixes` | `api_affixes` | 登录 | 词缀表（前缀/后缀 + 例词数） |
| GET | `/api/audio/<path:word>` | `api_audio` | 登录 | 单词发音（英音 accent=uk / 美音 accent=us，默认美音）。 |
| GET | `/api/book` | `api_book` | 登录 | 我的单词本 |
| POST | `/api/book` | `api_book_op` | 登录 | 单词本增删（action=add/remove） |
| GET | `/api/book.csv` | `api_book_csv` | 登录 | 导出单词本 CSV（带 BOM，Excel 直接打开） |
| GET | `/api/contain` | `api_contain` | 登录 | 字面包含拆解（如 abandon = a + band + on） |
| GET | `/api/def/<path:word>` | `api_def` | 登录 | 英文释义（优先本地缓存，缺了才取词典） |
| GET | `/api/graph` | `api_graph` | 登录 | 全库形近骨架图（nodes/edges） |
| GET | `/api/health` | `api_health` | 公开 | 健康检查：给容器 / 反向代理 / CI 用，只读一次词数，不暴露用户数据 |
| GET | `/api/letters` | `api_letters` | 登录 | 字母索引统计（A-Z 各多少词） |
| GET | `/api/overview` | `api_overview` | 登录 | 学习概览：总词数/义项/近义/今日计划/连续天数 |
| GET | `/api/quiz` | `api_quiz` | 登录 | 取一组训练题（n 道） |
| POST | `/api/quiz/log` | `api_quiz_log` | 登录 | 提交训练对错，写 quiz_records |
| GET | `/api/reading-syn` | `api_reading_syn` | 登录 | 阅读替换：按标签分组（熟词僻义单列） |
| POST | `/api/reading-syn` | `api_reading_syn_add` | 登录 | 加阅读替换 |
| DELETE | `/api/reading-syn/<int:pid>` | `api_reading_syn_delete` | 登录 | 删阅读替换 |
| PUT | `/api/reading-syn/<int:pid>` | `api_reading_syn_update` | 登录 | 改阅读替换 |
| GET | `/api/search` | `api_search` | 登录 | 六层搜索：词条/前缀/包含/主释义/义项/替换 + 编辑距离 1 纠错 |
| GET | `/api/sense-suggest` | `api_sense_suggest` | 登录 | 按中文释义给某词推荐可挂的义项 |
| GET | `/api/sense/<int:sid>` | `api_sense` | 登录 | 单义项详情 |
| GET | `/api/similar` | `api_similar` | 登录 | 某词的形近组（无现成组时按编辑距离现算） |
| GET | `/api/similar_groups` | `api_similar_groups` | 登录 | 形近组列表（按首字母） |
| GET | `/api/study` | `api_study` | 登录 | 学习记录分页 |
| POST | `/api/study/log` | `api_study_log` | 登录 | 提交一次学习结果（known/unknown） |
| POST | `/api/synonym` | `api_add_synonym` | 登录 | 给义项加近义词（只落库，图上只画词库内词条） |
| DELETE | `/api/synonym/<int:sid>` | `api_del_synonym` | 登录 | 删义项近义词 |
| DELETE | `/api/theme/<path:name>` | `api_delete_theme` | 登录 | 删话题（词条回落到未分类） |
| GET | `/api/theme/<path:name>` | `api_theme` | 登录 | 话题详情：词表分页 |
| PUT | `/api/theme/<path:name>` | `api_update_theme` | 登录 | 改话题（名称/描述） |
| PUT | `/api/theme/<path:name>/words` | `api_theme_words` | 登录 | 话题内词表（供前端本地筛选） |
| GET | `/api/themes` | `api_themes` | 登录 | 话题列表（含内置/自建、词数） |
| POST | `/api/themes` | `api_create_theme` | 登录 | 新建话题 |
| POST | `/api/word` | `api_add_word` | 登录 | 新增单词（重名 409） |
| DELETE | `/api/word/<int:wid>` | `api_delete_word` | 登录 | 删单词（连同义项与关系） |
| GET | `/api/word/<int:wid>` | `api_word` | 登录 | 单词详情：义项、义项近义、形近组、搭配、话题 |
| PUT | `/api/word/<int:wid>` | `api_update_word` | 登录 | 改单词（拼写/音标/等级） |
| GET | `/api/words` | `api_words` | 登录 | 分页词表（page/size，size 夹在 6~600） |
| GET | `/api/writing` | `api_writing` | 登录 | 作文句式 30 条 / 7 类 |
| POST | `/api/writing` | `api_writing_add` | 登录 | 加作文句式 |
| DELETE | `/api/writing/<int:pid>` | `api_writing_delete` | 登录 | 删作文句式 |
| PUT | `/api/writing/<int:pid>` | `api_writing_update` | 登录 | 改作文句式 |
| GET | `/demo` | `demo_login` | 登录 | 一键体验：直接用主演示账号登录（求职演示用，账号只用于本地展示）。 |
| GET/POST | `/login` | `login` | 公开 | 登录页（POST 提交账号密码） |
| GET | `/logout` | `logout` | 登录 | 退出登录 |
| GET/POST | `/register` | `register` | 公开 | 注册页（POST 建号） |
| GET | `/static/<path:filename>` | `static` | 公开 | 静态资源 |
