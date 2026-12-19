# 学生上云：把词巢挂到公网（三条路线）

按「花多少钱 / 能撑多久 / 适合什么场景」排，先选路线再照命令抄。

| 路线 | 成本 | 能撑住吗 | 适合 |
| --- | --- | --- | --- |
| A. 本机 + Cloudflare 临时隧道 | 0 元 | 电脑开着就在，关机即断，URL 每次重启都变 | 面试前 10 分钟发给面试官看一眼 |
| B. 国内学生机（阿里云 / 腾讯云） | 0~99 元/年 | 7×24，独立公网 IP | 简历上写「在线地址」，长期可访问 |
| C. 免费 PaaS（Render / Railway 等） | 0 元起 | 会休眠；免费层磁盘不持久，SQLite 重启回滚 | 不推荐给本项目 |

> 本项目是 Flask + SQLite（单文件 + WAL），**必须有可写、持久的磁盘**。所以优先 A/B，别选「文件系统是临时的」免费层。

---

## 路线 A：0 元，把本机 5001 暴露成 https 链接（5 分钟）

前置：本机服务已在跑，`http://127.0.0.1:5001/api/health` 返回 200。

```powershell
# 1) 装 cloudflared（一次即可）
winget install --id Cloudflare.cloudflared

# 2) 换掉演示密钥，并让 Cookie 走 Secure（隧道是 https）
$env:WORDNEST_SECRET = "换成你自己的随机串"
$env:WORDNEST_HTTPS = "1"
$env:PORT = "5001"
# 重启服务（先关掉旧的 pythonw，再起）
Get-Process pythonw -ErrorAction SilentlyContinue |
  Where-Object { $_.Path -like '*第一个项目*' } | Stop-Process -Force
Start-Process .\.venv\Scripts\pythonw.exe -ArgumentList run_server.py -WorkingDirectory .

# 3) 开隧道（另开一个终端窗口，保持它不关）
cloudflared tunnel --url http://127.0.0.1:5001
```

终端会打印一行 `https://<随机名>.trycloudflare.com`，这就是公网地址；手机浏览器也能直接打开。

注意：

- 这是 Quick Tunnel，官方定位是测试/开发：无 uptime 保证，URL 每次重启都变，进程一停就失效。
- 想固定域名：注册 Cloudflare 账号 + 一个域名（约 30 元/年），改用 named tunnel（`cloudflared tunnel create/login`），再把域名 CNAME 指过去。
- 电脑休眠/断网 = 站点 404；面试演示前先自己打开确认一遍。

### A2. cloudflared 报 429 时的备用隧道（tunnelmole）

国内家宽 IP 申请 Quick Tunnel 有时会被 Cloudflare 限流：日志出现
`quick tunnel provisioning failed with status 429`，重试几次也一样。这时换 tunnelmole（免费、免注册）：

```powershell
npm install -g tunnelmole
.\tools\public_demo.ps1          # 起服务 + 隧道，直接打印 https 地址
.\tools\public_demo.ps1 -Stop    # 演示完一起关掉
```

脚本会读项目根 `.env`（`WORDNEST_SECRET` / `WORDNEST_HTTPS=1` / `PORT`），等 `/api/health` 通过后再开隧道，地址写到 `.public_url.txt`（已 gitignore）。
注意隧道的免费子域名会带上本机公网 IP（形如 `https://xxxx-ip-1-2-3-4.tunnelmole.net`），只适合临时演示，**不要写进简历**；要固定、干净的域名还是走路线 B。

---

## 路线 B：国内学生机（真服务器，7×24）

### B1. 阿里云「云工开物」学生权益

- 学生认证（学信网可查学籍）后可领 **300 元无门槛券**，在指定用券专区买轻量/ECS 可做到 0 元；
- 另有 **99 元/年、1 核 2G** 的学生 ECS（续费同价），但这台**不能用** 300 元券；
- 活动与规则以官网当期页面为准：<https://help.aliyun.com/document_detail/2881975.html>、<https://www.aliyun.com/product/swas>

### B2. 腾讯云「云+校园」

- 学生认证后：轻量应用服务器 2 核 2G / 4M，3 个月 25.92 元（约 8.64 元/月），限购 1 台；
- 活动页：<https://cloud.tencent.com/act/pro/campus2026>

1 核 2G 跑本项目足够（gunicorn 单进程 4 线程 + SQLite，常驻内存约 100–200 MB）。买完记得在控制台**安全组放行 8000**（或你映射的端口）。

### B3. 上机步骤（Ubuntu 22.04/24.04，Docker）

```bash
# 1) 装 Docker（官方脚本）
curl -fsSL https://get.docker.com | sh
sudo systemctl enable --now docker

# 2) 拉代码（国内 Gitee 更快；GitHub 慢可先 git clone gitee 再改远端）
git clone https://gitee.com/zgzsdt/wordnest.git
cd wordnest

# 3) 构建（上下文约 20MB，截图/.venv 已被 .dockerignore 排掉）
sudo docker build -t wordnest .

# 4) 跑起来：数据放命名卷，密钥走环境变量，公网关掉一键演示登录
sudo docker run -d --name wordnest \
  -p 8000:8000 \
  -e WORDNEST_SECRET="$(python3 -c 'import secrets;print(secrets.token_urlsafe(48))')" \
  -e WORDNEST_DEMO=0 \
  -v wordnest_data:/data \
  --restart unless-stopped \
  wordnest

# 5) 自检
curl -s http://127.0.0.1:8000/api/health
# {"ok":true,"db":"ok","words":...}
```

浏览器打开 `http://<服务器公网IP>:8000` 即可；不绑域名就不用 ICP 备案，绑国内域名才需要备案。

常用运维：

```bash
sudo docker logs -f wordnest                 # 看访问日志（gunicorn --access-logfile -）
sudo docker restart wordnest                 # 重启
git pull && sudo docker build -t wordnest . \
  && sudo docker rm -f wordnest && sudo docker run ...   # 更新（参数同上）
# 在线备份（不停服）
sudo docker exec wordnest python -c "import sqlite3;c=sqlite3.connect('/data/words.db');c.execute(\"VACUUM INTO '/data/backup.db'\")"
```

想上 HTTPS 再加 nginx + certbot（`docs/deploy.md` 第 2 节已有配置样例）；走 HTTPS 时给容器补 `-e WORDNEST_HTTPS=1`，Cookie 才会带 `Secure`。

---

## 路线 C：为什么免费 PaaS 不适合本项目

- Render / Railway 免费层会在闲置后休眠，冷启动几十秒；免费层**没有持久磁盘**，容器重建后 SQLite 回到镜像里的种子库，用户新增的词、学习记录全丢。
- Vercel / Netlify 只跑静态或短时函数，Flask 长驻进程 + SQLite 落盘跑不了。
- 真要用，得买带持久卷的实例（价格接近一台学生机），不如直接 B。

---

## 上线前必做（三条都做了再发链接）

1. `WORDNEST_SECRET` 换随机串（日志里不应再出现 `[warn] 未设置 WORDNEST_SECRET`）。
2. `WORDNEST_DEMO=0`，否则任何人都能一键进演示账号。
3. 仓库里的 `words.db` 含 8 个演示账号和历史记录：上线前换干净库，或把仓库转私有。
