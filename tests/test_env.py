# -*- coding: utf-8 -*-
"""本地 .env 读取：只补位、不覆盖已有环境变量。"""
import os

import env_local


def test_load_env_fills_missing_and_keeps_existing(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text('WN_TEST_A=1\n# 注释行\nWN_TEST_B="two"\n\nWN_TEST_C=\'three\'\n', encoding="utf-8")
    monkeypatch.delenv("WN_TEST_A", raising=False)
    monkeypatch.setenv("WN_TEST_B", "already")

    loaded = env_local.load_env(str(f))

    assert os.environ["WN_TEST_A"] == "1"
    assert os.environ["WN_TEST_C"] == "three"        # 单引号也剥掉
    assert os.environ["WN_TEST_B"] == "already"      # 不覆盖
    assert "WN_TEST_B" not in loaded
    assert env_local.load_env(str(tmp_path / "nope.env")) == {}


def test_env_file_is_gitignored():
    """密钥模板在仓库里，真 .env 不能进 git"""
    root = os.path.dirname(os.path.abspath(env_local.__file__))
    text = open(os.path.join(root, ".gitignore"), encoding="utf-8").read()
    assert ".env" in text
