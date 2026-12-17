# -*- coding: utf-8 -*-
"""极简 .env 读取：不引入 python-dotenv，只在环境变量没设置时补位。

用法（必须在 import app / db 之前调用，WORDS_DB、WORDNEST_SECRET 才生效）：
    from env_local import load_env
    load_env()
"""
import os

ENV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


def load_env(path=None, override=False):
    """读 KEY=VALUE 行；跳过空行与 # 注释；返回实际填进去的键。"""
    path = path or ENV_FILE
    if not os.path.exists(path):
        return {}
    loaded = {}
    with open(path, encoding="utf-8-sig") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if not key:
                continue
            if override or key not in os.environ:
                os.environ[key] = value
                loaded[key] = value
    return loaded
