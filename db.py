# -*- coding: utf-8 -*-
"""数据层：SQLite 连接、建表、索引、老库迁移。

设计要点
--------
1. 连接挂在 Flask 的 g 上，请求结束关闭；开启外键约束，删词级联清理子表。
2. WAL 日志模式 + 内存缓存，读多写少的词典场景下并发读不阻塞。
3. 所有关联键都在 DDL 里声明 REFERENCES，并在迁移时补索引。
"""
import os
import sqlite3

from flask import g

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "words.db")


def connect():
    """新建一条连接（脚本/后台任务用），调用方负责 close。"""
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA cache_size = -16000")      # 约 16MB 页缓存
    conn.execute("PRAGMA temp_store = MEMORY")
    return conn


def get_db():
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ---------------------------------------------------------------------
# 表结构：主表 + 子表 + 关联表（全部带外键）
# ---------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    nickname      TEXT DEFAULT '',
    created_at    TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS words (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    word       TEXT NOT NULL,
    phonetic   TEXT DEFAULT '',
    pos        TEXT DEFAULT '',
    meaning    TEXT NOT NULL,
    example    TEXT DEFAULT '',
    example_zh TEXT DEFAULT '',
    freq       INTEGER DEFAULT 0,
    source     TEXT DEFAULT '',
    level      TEXT DEFAULT '',
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);

-- 一词多义
CREATE TABLE IF NOT EXISTS word_senses (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id    INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    sense_no   INTEGER DEFAULT 1,
    pos        TEXT DEFAULT '',
    meaning    TEXT NOT NULL,
    example    TEXT DEFAULT '',
    example_zh TEXT DEFAULT ''
);

-- 一义多词：sense_id 指向具体义项，同一个词的不同义项可以挂不同的近义词
CREATE TABLE IF NOT EXISTS word_synonyms (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id     INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    sense_id    INTEGER REFERENCES word_senses(id) ON DELETE CASCADE,
    meaning     TEXT NOT NULL,
    syn_word    TEXT NOT NULL,
    syn_meaning TEXT DEFAULT ''
);

-- 常见搭配
CREATE TABLE IF NOT EXISTS word_collocations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id    INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    sense_id   INTEGER REFERENCES word_senses(id) ON DELETE SET NULL,
    phrase     TEXT NOT NULL,
    meaning    TEXT DEFAULT '',
    example    TEXT DEFAULT '',
    example_zh TEXT DEFAULT ''
);

-- 词根词缀
CREATE TABLE IF NOT EXISTS affixes (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    kind    TEXT NOT NULL,              -- prefix / root / suffix
    affix   TEXT NOT NULL,
    meaning TEXT DEFAULT ''
);

-- 词与词根的关联（多对多，预先算好，前端不再全表扫描）
CREATE TABLE IF NOT EXISTS word_affixes (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id  INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    affix_id INTEGER NOT NULL REFERENCES affixes(id) ON DELETE CASCADE,
    kind     TEXT DEFAULT '',
    pos_in   TEXT DEFAULT '',           -- 在词中的位置：head / middle / tail
    UNIQUE (word_id, affix_id)
);

-- 形近词组
CREATE TABLE IF NOT EXISTS similar_groups (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    reason TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS similar_words (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id INTEGER REFERENCES similar_groups(id) ON DELETE CASCADE,
    word_id  INTEGER REFERENCES words(id) ON DELETE SET NULL,
    word     TEXT NOT NULL,
    phonetic TEXT DEFAULT '',
    pos      TEXT DEFAULT '',
    meaning  TEXT DEFAULT '',
    ord      INTEGER DEFAULT 0
);

-- 单词本（用户与单词的多对多，带学习状态）
CREATE TABLE IF NOT EXISTS user_words (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    word_id  INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    status   TEXT DEFAULT 'new',        -- new / learning / mastered
    starred  INTEGER DEFAULT 0,
    added_at TEXT DEFAULT (datetime('now','localtime')),
    UNIQUE (user_id, word_id)
);

-- 学习流水（打卡、排行、正确率都从这张表算）
CREATE TABLE IF NOT EXISTS study_logs (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    word_id INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    result  TEXT DEFAULT 'known',       -- known / fuzzy / unknown
    day     TEXT NOT NULL,
    ts      TEXT DEFAULT (datetime('now','localtime'))
);

-- 训练场答题记录
CREATE TABLE IF NOT EXISTS quiz_records (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    word_id INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    correct INTEGER DEFAULT 0,
    day     TEXT NOT NULL,
    ts      TEXT DEFAULT (datetime('now','localtime'))
);

-- 阅读文章与文章内嵌单词（点词查义）
CREATE TABLE IF NOT EXISTS articles (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    title    TEXT NOT NULL,
    subtitle TEXT DEFAULT '',
    body     TEXT NOT NULL,
    level    TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS article_words (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    word_id    INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    token      TEXT DEFAULT '',
    UNIQUE (article_id, word_id)
);

-- 朗文英英释义缓存
CREATE TABLE IF NOT EXISTS word_defs (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    word      TEXT UNIQUE NOT NULL,
    word_id   INTEGER REFERENCES words(id) ON DELETE SET NULL,
    data      TEXT NOT NULL,
    cached_at TEXT DEFAULT (datetime('now','localtime'))
);
"""

INDEXES = """
CREATE UNIQUE INDEX IF NOT EXISTS ux_words_word   ON words(word COLLATE NOCASE);
CREATE INDEX        IF NOT EXISTS ix_words_freq   ON words(freq DESC);
CREATE INDEX        IF NOT EXISTS ix_words_level  ON words(level);
CREATE INDEX        IF NOT EXISTS ix_senses_word  ON word_senses(word_id);
CREATE INDEX        IF NOT EXISTS ix_syn_word     ON word_synonyms(word_id);
CREATE INDEX        IF NOT EXISTS ix_syn_sense    ON word_synonyms(sense_id);
CREATE INDEX        IF NOT EXISTS ix_collo_word   ON word_collocations(word_id);
CREATE INDEX        IF NOT EXISTS ix_collo_sense  ON word_collocations(sense_id);
CREATE INDEX        IF NOT EXISTS ix_wa_word      ON word_affixes(word_id);
CREATE INDEX        IF NOT EXISTS ix_wa_affix     ON word_affixes(affix_id);
CREATE UNIQUE INDEX IF NOT EXISTS ux_affix        ON affixes(kind, affix);
CREATE INDEX        IF NOT EXISTS ix_sw_word      ON similar_words(word COLLATE NOCASE);
CREATE INDEX        IF NOT EXISTS ix_sw_group     ON similar_words(group_id);
CREATE INDEX        IF NOT EXISTS ix_sw_wordid    ON similar_words(word_id);
CREATE INDEX        IF NOT EXISTS ix_uw_user      ON user_words(user_id);
CREATE INDEX        IF NOT EXISTS ix_uw_word      ON user_words(word_id);
CREATE INDEX        IF NOT EXISTS ix_sl_user_day  ON study_logs(user_id, day);
CREATE INDEX        IF NOT EXISTS ix_sl_word      ON study_logs(word_id);
CREATE INDEX        IF NOT EXISTS ix_qr_user_day  ON quiz_records(user_id, day);
CREATE INDEX        IF NOT EXISTS ix_aw_article   ON article_words(article_id);
CREATE INDEX        IF NOT EXISTS ix_defs_wordid  ON word_defs(word_id);
"""


def _columns(conn, table):
    return {r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)}


def _migrate(conn):
    """在旧库上补齐新列，并把历史数据补上关联键（幂等，可重复执行）。"""
    # 1) 补列
    if "level" not in _columns(conn, "words"):
        conn.execute("ALTER TABLE words ADD COLUMN level TEXT DEFAULT ''")
    if "sense_id" not in _columns(conn, "word_synonyms"):
        conn.execute("ALTER TABLE word_synonyms ADD COLUMN sense_id INTEGER "
                     "REFERENCES word_senses(id) ON DELETE CASCADE")
    if "sense_id" not in _columns(conn, "word_collocations"):
        conn.execute("ALTER TABLE word_collocations ADD COLUMN sense_id INTEGER "
                     "REFERENCES word_senses(id) ON DELETE SET NULL")
    if "word_id" not in _columns(conn, "word_defs"):
        conn.execute("ALTER TABLE word_defs ADD COLUMN word_id INTEGER "
                     "REFERENCES words(id) ON DELETE SET NULL")
    if "nickname" not in _columns(conn, "users"):
        conn.execute("ALTER TABLE users ADD COLUMN nickname TEXT DEFAULT ''")
    if "reason" not in _columns(conn, "similar_groups"):
        conn.execute("ALTER TABLE similar_groups ADD COLUMN reason TEXT DEFAULT ''")
    if "theme" not in _columns(conn, "words"):
        conn.execute("ALTER TABLE words ADD COLUMN theme TEXT DEFAULT ''")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_words_theme ON words(theme)")
    # 近义的关系类型：synonym 同义 / replace 阅读里的同义替换 / category 同类词
    if "kind" not in _columns(conn, "word_synonyms"):
        conn.execute("ALTER TABLE word_synonyms ADD COLUMN kind TEXT DEFAULT 'synonym'")

    # 2) similar_words 重建一次，补上 group_id / word_id 外键
    if "word_id" not in _columns(conn, "similar_words"):
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.executescript("""
        CREATE TABLE similar_words_new (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER REFERENCES similar_groups(id) ON DELETE CASCADE,
            word_id  INTEGER REFERENCES words(id) ON DELETE SET NULL,
            word     TEXT NOT NULL,
            phonetic TEXT DEFAULT '',
            pos      TEXT DEFAULT '',
            meaning  TEXT DEFAULT '',
            ord      INTEGER DEFAULT 0
        );
        INSERT INTO similar_words_new (id, group_id, word, phonetic, pos, meaning, ord)
            SELECT id, group_id, word, phonetic, pos, meaning, ord FROM similar_words;
        DROP TABLE similar_words;
        ALTER TABLE similar_words_new RENAME TO similar_words;
        """)
        conn.execute("PRAGMA foreign_keys = ON")

    # 3) 去掉重复词条（保留 id 最小的），把子表指向保留的那条
    dup = conn.execute(
        "SELECT word, MIN(id) keep, COUNT(*) c FROM words "
        "GROUP BY word COLLATE NOCASE HAVING c > 1 LIMIT 1").fetchone()
    while dup:
        keep = dup["keep"]
        for t in ("word_senses", "word_synonyms", "word_collocations", "word_affixes",
                  "user_words", "study_logs", "quiz_records"):
            conn.execute(
                "UPDATE OR IGNORE %s SET word_id=? WHERE word_id IN "
                "(SELECT id FROM words WHERE word=? COLLATE NOCASE AND id<>?)" % t,
                (keep, dup["word"], keep))
        conn.execute(
            "DELETE FROM words WHERE word=? COLLATE NOCASE AND id<>?", (dup["word"], keep))
        dup = conn.execute(
            "SELECT word, MIN(id) keep, COUNT(*) c FROM words "
            "GROUP BY word COLLATE NOCASE HAVING c > 1 LIMIT 1").fetchone()

    # 4) 历史数据补关联键
    conn.execute("""
        UPDATE word_synonyms SET sense_id = (
            SELECT s.id FROM word_senses s
            WHERE s.word_id = word_synonyms.word_id
              AND (s.meaning LIKE '%' || word_synonyms.meaning || '%'
                   OR word_synonyms.meaning LIKE '%' || s.meaning || '%')
            ORDER BY s.sense_no LIMIT 1)
        WHERE sense_id IS NULL
    """)
    conn.execute("""
        UPDATE similar_words SET word_id = (
            SELECT w.id FROM words w WHERE w.word = similar_words.word COLLATE NOCASE LIMIT 1)
        WHERE word_id IS NULL
    """)
    conn.execute("""
        UPDATE word_defs SET word_id = (
            SELECT w.id FROM words w WHERE w.word = word_defs.word COLLATE NOCASE LIMIT 1)
        WHERE word_id IS NULL
    """)
    # 5) 单词本状态校准：有记录且答对过的标 mastered
    conn.execute("""
        UPDATE user_words SET status = 'mastered'
        WHERE status <> 'mastered' AND EXISTS (
            SELECT 1 FROM study_logs l
            WHERE l.user_id = user_words.user_id AND l.word_id = user_words.word_id
              AND l.result = 'known')
    """)


def init_db():
    """建表 + 迁移 + 索引。进程启动时调用一次。"""
    conn = connect()
    try:
        conn.executescript(SCHEMA)
        _migrate(conn)
        conn.executescript(INDEXES)
        conn.commit()
    finally:
        conn.close()