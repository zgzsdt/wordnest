# -*- coding: utf-8 -*-
"""pytest 公共夹具。

关键点：测试不能碰真库。words.db 是 WAL 模式、服务随时会写，
所以用 SQLite 的 VACUUM INTO 导一份干净副本给测试用（WORDS_DB 指过去），
测完删掉，跑多少次都不影响用户数据。
"""
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_TMP = Path(tempfile.mkdtemp(prefix="wordnest_test_"))
DB = _TMP / "words.db"


def _make_db():
    src = sqlite3.connect(ROOT / "words.db")
    src.execute("VACUUM INTO ?", (str(DB),))     # 带 WAL 也能导出成一致的快照
    src.close()
    os.environ["WORDS_DB"] = str(DB)


_make_db()

import app as appmod     # noqa: E402  （必须在 WORDS_DB 设好之后再导入）


@pytest.fixture()
def app():
    appmod.app.config.update(TESTING=True)
    return appmod.app


@pytest.fixture()
def client(app):
    """已登录的客户端（演示账号 id=5）"""
    c = app.test_client()
    with c.session_transaction() as s:
        s["user_id"] = 5
        s["username"] = "26101720725"
        s["nickname"] = "王一然"
    return c


@pytest.fixture()
def anon(app):
    """未登录的客户端"""
    return app.test_client()
