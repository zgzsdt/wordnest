# -*- coding: utf-8 -*-
"""WSGI 入口：给 gunicorn / uWSGI 用（本地开发仍然双击 start.bat）

    gunicorn wsgi:app --preload -w 1 --threads 4 -b 0.0.0.0:8000

bootstrap() 是幂等的：建表 / 迁移 / 种子数据，重复执行不会重复写入。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from env_local import load_env

load_env()                  # 容器里用 -e 传更好；没传就读挂进来的 .env

from app import app, bootstrap

bootstrap()

application = app          # 有些平台（PythonAnywhere）认 wsgi.application
