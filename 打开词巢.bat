@echo off
rem ============================================================
rem  WordNest launcher
rem  1) if port 5001 is already listening, just open the page
rem  2) otherwise start the local server silently, wait, verify
rem  3) on failure keep the window open so the error is visible
rem ============================================================
setlocal
cd /d "%~dp0"
set "PORT=5001"

netstat -ano | findstr /c:":5001" | findstr /i "LISTENING" >nul
if errorlevel 1 (
  start "" ".venv\Scripts\pythonw.exe" run_server.py >nul 2>&1
  ping -n 6 127.0.0.1 >nul
)

netstat -ano | findstr /c:":5001" | findstr /i "LISTENING" >nul
if errorlevel 1 (
  echo.
  echo  [X] WordNest server did not start on port 5001.
  echo      Check: .venv exists, and no other program is using 5001.
  echo.
  pause
  exit /b 1
)

start "" "http://127.0.0.1:5001/#/home"
endlocal