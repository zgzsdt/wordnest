# 词巢 WordNest —— 部署镜像
# 构建：docker build -t wordnest .
# 运行：docker run -d --name wordnest -p 8000:8000 -e WORDNEST_SECRET=<随机串> -v wordnest_data:/data wordnest
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    WORDS_DB=/data/words.db

WORKDIR /app

# 依赖单独一层，改代码不用重装包
COPY requirements.txt requirements-deploy.txt ./
RUN pip install --no-cache-dir -r requirements-deploy.txt \
    && find /usr/local/lib/python3.13 -name "*.pyc" -delete

COPY . .

# 首次启动把仓库里的种子库带进数据目录（命名卷首次挂载会自动 copy 进去）
RUN mkdir -p /data && cp words.db /data/words.db

VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
  CMD python -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health').status==200 else 1)"

# SQLite + WAL：单进程多线程比多进程安全，别开 -w 4
CMD ["gunicorn", "wsgi:app", \
     "--preload", "-w", "1", "--threads", "4", "--worker-class", "gthread", \
     "-b", "0.0.0.0:8000", "--timeout", "60", "--access-logfile", "-"]
