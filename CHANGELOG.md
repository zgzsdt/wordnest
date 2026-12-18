# 变更记录（WordNest 词巢）

按时间倒序，每条都对应仓库里的一个提交，方便面试时讲“改了什么、为什么改、怎么验证”。

## 2026-12-17 工程化与安全收口

| 提交 | 内容 | 验证 |
| --- | --- | --- |
| `feb5355` | 词库/单词本列表改成滚动加载：首屏 20 条，滚到底用 `IntersectionObserver` 自动续拉，底部只留「加载更多 / 已经到底了」，去掉页码与上一页下一页；切搜索、字母、排序会自动重置；带请求序号丢弃过期响应 | 浏览器实测：首屏 20 → 滚一次 60 → 120，`ay` 80 条一次拉完且无重复，控制台 0 报错 |
| `7b42849` | 注册限速（同 IP 1 小时 5 个号）+ 用户名白名单 + 密码 6~128 位；单词本 `GET /api/book.csv` 导出（BOM、前端「导出 CSV」按钮）；404/405/500 换成品牌错误页；备份脚本备份后自查 `integrity_check` 与词数；`.editorconfig` | 41 passed；实测 CSV 200 / 1,978 B；备份 `integrity_check=ok, words=6570` |
| `ef0f52e` | `/demo` 一键演示登录默认开、公网可 `WORDNEST_DEMO=0` 关成 404；`/api/*` 加 `Cache-Control: no-store`；回归 38 条 | 38 passed；`/demo` 开关用例 |
| `bd958b7` | 前端补 `unhandledrejection` 兜底提示（漏 catch 也弹 toast，401 不重复弹）；`tools/dump_routes.py` 自动生成 `docs/api.md`（47 条路由、方法/鉴权/说明） | `node --check` 通过；37 passed |
| `e3ed151` | 只读接口全量冒烟（21 个 GET 逐个断言 200 + `ok:true`）；`tools/install_backup_task.ps1` 注册每日备份并能 `-Check/-Remove`；部署文档补用法 | 37 passed；PS 5.1 下备份实测 14.6 MB |
| `a79fcdc` | 回归扩到 36 条：义项近义新增→查库→删除、学习/训练写日志；`.dockerignore` 排除真 `.env`，避免密钥烤进镜像 | 36 passed；镜像层不再含 `.env` |
| `9ccb06a` | README 目录结构/运行说明按现状重写；两个 15 MB 备份库移出版本库 | `git ls-files` 复查 |
| `2326691` | `.env` 自动读取（`env_local.py`）、`.gitignore` 排除 `.env`；干净 venv 验证 requirements 可装 | 全新 venv 装出 Flask 3.1.3 / Werkzeug 3.1.9 |
| `fcbdea7` | 安全与健壮性：响应头、Cookie SameSite、写接口来源校验、登录限速、词条/页码/超大整数边界 | 回归 32 条；跨站 POST 403 |
| `b1cac6c` | README 实测基线表；`tools/backup_db.ps1` 在线备份（VACUUM INTO + 保留 N 份） | 备份库 `integrity_check=ok` |
| `bc5024a` | `/api/health` 探活、`wsgi.py`、Dockerfile（单进程多线程配 WAL）、部署文档、CI 增加镜像构建 job | CI 两个 job 全绿 |
| `0133a34` | 统一错误出口、依赖锁版本、MIT 许可、pytest 16 条、GitHub Actions、README 数字对齐真实库 | 16 passed |
| `eef1bcb` | 搜索升级：6 层命中（词条/前缀/包含/主释义/义项/替换）+ 编辑距离 1 的拼写纠错 | 购买→11 条、suceptible→susceptible |
| `cd336a2` | 词群图补「+N 还有没上图」角标（点它定位右侧清单）；会话密钥改走环境变量 | 8 个词实测最小净间距 14.2 px |

## 2026-12-15 之前

- 数据层：18 张表、24 个索引、WAL；一词多义 → 义项近义 → 反向近义 → 形近/同根 → 话题/阅读替换/作文句式 多层关系。
- 性能：`/api/words` 从全量 7,181 ms / 5.94 MB 改成分页 9.8 ms / 4.4 KB，N+1 子表查询改 `IN` 批量 + 预计算关联。
- 功能：话题网络自建增删改、词形拆解、熟词僻义分类、短语翻译、词群图互相跳转与页内编辑。
