# 部署与上线（WordNest）

目标：把「只有本机能跑」变成「有一台机器就能跑」。三种方式按投入从低到高排，选一种即可。

---

## 0. 上线前必须先处理的三件事（安全）

| 问题 | 现状 | 上线前要做 |
| --- | --- | --- |
| 会话密钥 | `WORDNEST_SECRET` 未设置时用演示密钥，日志会打 warn | 设成随机串：`python -c "import secrets;print(secrets.token_urlsafe(48))"` |
| 演示库里的真用户 | `words.db` 里有 8 个账号（含密码哈希）和历史学习记录，且随仓库公开 | 要么把仓库转私有，要么上线前换一份"干净库"（只留演示账号 / 重置密码） |
| 写权限 | 数据库是 SQLite + WAL，会在库旁边建 `-wal`、`-shm` | 数据目录必须可写，且**不要**放在只读镜像层里（用卷 / 挂载） |

---

## 1. 方式 A：Windows 本机（现在就能演示）

```powershell
cd "C:\Users\27916\Desktop\求职\第一个项目——英语单词"
$env:WORDNEST_SECRET = "换成你自己的随机串"
$env:PORT = "5001"
.\.venv\Scripts\python.exe run_server.py
# 浏览器打开 http://127.0.0.1:5001
```

给面试官远程看：路由器端口映射 + 内网穿透（frp / cpolar / ngrok 任选），把 5001 暴露成一个 https 域名。注意穿透工具默认公网可访问，先设 `WORDNEST_SECRET`，别用演示密钥。

---

## 2. 方式 B：Docker（推荐，云主机 / 本机都一样）

仓库根已经有 `Dockerfile`、`.dockerignore`、`requirements-deploy.txt`、`wsgi.py`。

```bash
# 构建（上下文约 20 MB，截图和 .venv 已被 .dockerignore 排掉）
docker build -t wordnest .

# 运行：数据放命名卷，密钥走环境变量
docker run -d --name wordnest \
  -p 8000:8000 \
  -e WORDNEST_SECRET="$(python3 -c 'import secrets;print(secrets.token_urlsafe(48))')" \
  -v wordnest_data:/data \
  --restart unless-stopped \
  wordnest

# 自检
curl -s http://127.0.0.1:8000/api/health
# {"ok":true,"db":"ok","words":6590}
```

要点：

- 容器里 `WORDS_DB=/data/words.db`，首次创建命名卷时镜像会把种子库 copy 进卷；之后数据都在卷里，重建镜像不丢。
- `gunicorn` 用 `-w 1 --threads 4 --worker-class gthread`：SQLite + WAL 下多进程写容易撞锁，单进程多线程最稳。
- 图片里不含 `.venv`、`screenshots/`、`tools/_lw_extracted/`，镜像小、构建快。

### 云主机上再加一层反向代理（可选）

```nginx
server {
    listen 80;
    server_name your-domain.com;
    client_max_body_size 8m;
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

配 HTTPS：`certbot --nginx -d your-domain.com`。

---

## 3. 方式 C：免费 / 低配平台

| 平台 | 可行性 | 注意 |
| --- | --- | --- |
| 阿里云 / 腾讯云学生机 | 可行，最省心 | 1 核 2G 足够；按方式 B 跑 Docker |
| Railway / Render | 可行 | 需要 `Dockerfile`（已有）；免费额度会休眠，SQLite 要挂持久卷，否则每次重启数据回到种子库 |
| PythonAnywhere 免费版 | 可行 | 不能跑 Docker，用 `wsgi.py` 里的 `application`；磁盘 512 MB，别传截图 |
| Heroku | 可行 | 24h 免费额度已取消，不建议 |

免费平台的通病是**文件系统不持久**：SQLite 写在临时盘上，重启即回滚。要么挂卷，要么换 Postgres（本项目目前是 SQLite，换库属于改造，不在"整改"范围内）。

---

## 4. 上线检查表

- [ ] `WORDNEST_SECRET` 已设为随机串，日志里没有 `[warn] 未设置 WORDNEST_SECRET`
- [ ] 公网部署已设 `WORDNEST_DEMO=0`，访问 `/demo` 返回 404（否则谁都能一键进演示账号）
- [ ] `/api/health` 返回 `{"ok": true, ...}`，词数 > 6000
- [ ] 未登录访问 `/api/words` 返回 401 JSON（不是登录页 HTML）
- [ ] 跨站伪造写请求被拦：带 `Origin: https://evil.example` 的 POST 返回 403
- [ ] 响应头带 `X-Content-Type-Options` / `X-Frame-Options`；Cookie 带 `HttpOnly; SameSite=Lax`
- [ ] 上 HTTPS 后 `WORDNEST_HTTPS=1`，确认 Set-Cookie 里有 `Secure`
- [ ] `/api/nope` 返回 404 JSON，`/not-a-page` 返回 404 HTML
- [ ] 演示账号能登录、能搜"购买"出结果、词群图能画
- [ ] 数据库目录可写，容器重启后新加的词还在（`/api/health` 词数不变）
- [ ] 仓库可见性确认过（公开仓库里的 `words.db` 含真实账号 → 建议转私有或换干净库）
- [ ] 日志能落盘：`docker logs -f wordnest`

---

## 5. 回滚

```bash
docker stop wordnest && docker rm wordnest          # 容器删了，卷还在
docker run -d --name wordnest -p 8000:8000 \
  -e WORDNEST_SECRET=... -v wordnest_data:/data wordnest
```

数据库备份：`docker exec wordnest python -c "import sqlite3;c=sqlite3.connect('/data/words.db');c.execute(\"VACUUM INTO '/data/backup.db'\")"`，再把 `backup.db` copy 出来即可（在线备份不需要停服务）。

本机不想敲命令就用现成脚本（不停服务、自动只留最近 N 份）：

```powershell
pwsh -File tools\backup_db.ps1 -Keep 3
# backup ok: ...\backups\words-20261217-135137.db  (14.7 MB)
```

副本可直接 `PRAGMA integrity_check`（实测 `ok`）与 `SELECT COUNT(*) FROM words` 核对，是完整可用库。

想让它每天自动跑，注册一个 Windows 计划任务（不需要一直开着手动点）：

```powershell
pwsh -File tools\install_backup_task.ps1 -Check          # 先看会注册成什么
pwsh -File tools\install_backup_task.ps1                 # 注册：每天 03:30，留 7 份
pwsh -File tools\install_backup_task.ps1 -Remove         # 不想要了删掉
```

脚本会自动挑本机真实存在的 PowerShell（`Program Files\PowerShell\7\pwsh.exe` → 系统自带 `WindowsPowerShell\v1.0\powershell.exe`），不会把只存在于当前会话里的便携版写进任务；任务带 `StartWhenAvailable`，电脑 03:30 没开机也会在开机后补跑。`-Time` / `-Keep` 可改时间与保留份数。
