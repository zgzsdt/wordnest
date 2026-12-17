# -*- coding: utf-8 -*-
"""启动 Flask 服务（供 start.bat / 后台启动使用）

bootstrap() = 建表 / 迁移 + 灌入种子数据（幂等，重复执行不会重复写入）
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from env_local import load_env          # 先读 .env，再导 app（否则 WORDS_DB / 密钥读不到）

load_env()

from app import app, bootstrap

if __name__ == "__main__":
    bootstrap()
    port = int(os.environ.get("PORT", "5000"))   # 端口被占用时可用 set PORT=5001 启动
    app.run(host="127.0.0.1", port=port, debug=False)