@echo off
title MathPilot Stopper
echo ============================================
echo   Stopping MathPilot (backend + frontend)
echo ============================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and ($_.CommandLine -like '*uvicorn*app.main*' -or $_.CommandLine -like '*frontend*next*') } | ForEach-Object { Write-Host ('  stopping PID ' + $_.ProcessId + '  (' + $_.Name + ')'); Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
echo.
echo Done. If any MathPilot window is still open, just close it.
pause
