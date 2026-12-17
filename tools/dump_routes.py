# -*- coding: utf-8 -*-
"""把 app.py 里注册的路由导出成 docs/api.md（只读脚本，不改库不改代码）。
用法：.venv\\Scripts\\python.exe tools\\dump_routes.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("WORDS_DB", os.path.join(ROOT, "words.db"))

import app as appmod  # noqa: E402

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
NO_AUTH = {"/api/health", "/login", "/register", "/static/<path:filename>"}

# 一句话说明（函数 docstring 有的优先用 docstring，没有的取这里）
DESC = {
    "index": "首页（SPA 外壳）",
    "login": "登录页（POST 提交账号密码）",
    "register": "注册页（POST 建号）",
    "logout": "退出登录",
    "demo_login": "一键演示账号登录",
    "static": "静态资源",
    "api_health": "探活：不登录可用，库坏回 503",
    "api_overview": "学习概览：总词数/义项/近义/今日计划/连续天数",
    "api_letters": "字母索引统计（A-Z 各多少词）",
    "api_words": "分页词表（page/size，size 夹在 6~600）",
    "api_search": "六层搜索：词条/前缀/包含/主释义/义项/替换 + 编辑距离 1 纠错",
    "api_word": "单词详情：义项、义项近义、形近组、搭配、话题",
    "api_add_word": "新增单词（重名 409）",
    "api_update_word": "改单词（拼写/音标/等级）",
    "api_delete_word": "删单词（连同义项与关系）",
    "api_sense": "单义项详情",
    "api_add_synonym": "给义项加近义词（只落库，图上只画词库内词条）",
    "api_del_synonym": "删义项近义词",
    "api_affixes": "词缀表（前缀/后缀 + 例词数）",
    "api_affix": "词缀详情：例词分页",
    "api_writing": "作文句式 30 条 / 7 类",
    "api_writing_add": "加作文句式",
    "api_writing_update": "改作文句式",
    "api_writing_delete": "删作文句式",
    "api_reading_syn": "阅读替换：按标签分组（熟词僻义单列）",
    "api_reading_syn_add": "加阅读替换",
    "api_reading_syn_update": "改阅读替换",
    "api_reading_syn_delete": "删阅读替换",
    "api_sense_suggest": "按中文释义给某词推荐可挂的义项",
    "api_similar": "某词的形近组（无现成组时按编辑距离现算）",
    "api_similar_groups": "形近组列表（按首字母）",
    "api_contain": "字面包含拆解（如 abandon = a + band + on）",
    "api_graph": "全库形近骨架图（nodes/edges）",
    "api_book": "我的单词本",
    "api_book_csv": "导出单词本 CSV（带 BOM，Excel 直接打开）",
    "api_book_op": "单词本增删（action=add/remove）",
    "api_study": "学习记录分页",
    "api_study_log": "提交一次学习结果（known/unknown）",
    "api_quiz": "取一组训练题（n 道）",
    "api_quiz_log": "提交训练对错，写 quiz_records",
    "api_themes": "话题列表（含内置/自建、词数）",
    "api_theme": "话题详情：词表分页",
    "api_theme_words": "话题内词表（供前端本地筛选）",
    "api_create_theme": "新建话题",
    "api_update_theme": "改话题（名称/描述）",
    "api_delete_theme": "删话题（词条回落到未分类）",
    "api_def": "英文释义（优先本地缓存，缺了才取词典）",
    "api_audio": "单词发音（英音 accent=uk / 美音 accent=us，默认美音）",
}


def main():
    rules = sorted(appmod.app.url_map.iter_rules(), key=lambda r: (str(r.rule), sorted(r.methods)))
    lines = ["# 接口清单（由 `tools/dump_routes.py` 生成，勿手改）", "",
             "共 %d 条路由；`/api/*` 共 %d 条（其中写方法 %d 条）。" % (
                 len(rules),
                 sum(1 for r in rules if str(r.rule).startswith("/api/")),
                 sum(1 for r in rules if str(r.rule).startswith("/api/") and (r.methods & WRITE_METHODS)),
             ), "",
             "| 方法 | 路径 | 处理函数 | 鉴权 | 说明 |", "| --- | --- | --- | --- | --- |"]
    for r in rules:
        methods = sorted(m for m in r.methods if m not in {"HEAD", "OPTIONS"})
        fn = appmod.app.view_functions.get(r.endpoint)
        doc = (fn.__doc__ or "").strip().splitlines()
        note = doc[0].strip() if doc else DESC.get(r.endpoint, "")
        auth = "公开" if str(r.rule) in NO_AUTH else "登录"
        lines.append("| %s | `%s` | `%s` | %s | %s |" % (
            "/".join(methods), r.rule, r.endpoint, auth, note.replace("|", "\\|")))
    out = os.path.join(ROOT, "docs", "api.md")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("wrote %s (%d routes)" % (out, len(rules)))


if __name__ == "__main__":
    main()
