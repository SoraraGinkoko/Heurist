@echo off
title Heurist Stopper
echo ============================================
echo   Stopping Heurist (backend + frontend)
echo ============================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and ($_.CommandLine -like '*uvicorn*app.main*' -or $_.CommandLine -like '*frontend*next*') } | ForEach-Object { Write-Host ('  stopping PID ' + $_.ProcessId + '  (' + $_.Name + ')'); Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
echo.
echo Done. If any Heurist window is still open, just close it.
pause
