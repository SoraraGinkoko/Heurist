@echo off
cd /d "%~dp0"
title MathPilot Launcher

echo ============================================
echo   MathPilot one-click launcher
echo ============================================
echo.

echo [1/3] Starting backend  (FastAPI  :8000) ...
start "MathPilot Backend" /D "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"

echo [2/3] Starting frontend (Next.js  :3000) ...
start "MathPilot Frontend" /D "%~dp0frontend" cmd /k "npm run dev"

echo [3/3] Opening browser in 10s ...
timeout /t 10 /nobreak >nul
start "" "http://localhost:3000"

echo.
echo ============================================
echo  Done.
echo  - Keep the "MathPilot Backend"  window open.
echo  - Keep the "MathPilot Frontend" window open.
echo  - Ctrl+C inside a window stops that service.
echo  - This launcher window can be closed.
echo ============================================
pause
