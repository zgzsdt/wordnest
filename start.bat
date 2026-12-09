@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   WordNest 英语单词学习系统（Flask + SQLite）
echo   演示账号：26101720725 / 26101720725
echo   启动后浏览器会自动打开 http://127.0.0.1:5000
echo ============================================
if not exist ".venv\Scripts\python.exe" (
  echo 未找到虚拟环境，正在创建并安装依赖...
  python -m venv .venv
  .venv\Scripts\python.exe -m pip install -r requirements.txt
)
start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:5000"
.venv\Scripts\python.exe run_server.py
pause