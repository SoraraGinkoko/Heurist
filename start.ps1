# Heurist one-click silent start: backend + frontend hidden, logs to files, launcher exits.
$ErrorActionPreference = "SilentlyContinue"

$root = $PSScriptRoot
$logs = Join-Path $root "logs"
New-Item -ItemType Directory -Force -Path $logs | Out-Null

function Get-PortPid([int]$port) {
    $c = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($c) { return $c[0].OwningProcess }
    return $null
}

$backendPy = Join-Path $root "backend\.venv\Scripts\python.exe"
$bePid = Get-PortPid 8000
$fePid = Get-PortPid 3000

if (-not $bePid -and (Test-Path $backendPy)) {
    $p = Start-Process -FilePath $backendPy `
        -ArgumentList "-m", "uvicorn", "app.main:app", "--port", "8000" `
        -WorkingDirectory (Join-Path $root "backend") `
        -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logs "backend.log") `
        -RedirectStandardError (Join-Path $logs "backend.err.log") `
        -PassThru
    $bePid = $p.Id
}

if (-not $fePid) {
    $p = Start-Process -FilePath "cmd.exe" `
        -ArgumentList "/c", "npm run dev" `
        -WorkingDirectory (Join-Path $root "frontend") `
        -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logs "frontend.log") `
        -RedirectStandardError (Join-Path $logs "frontend.err.log") `
        -PassThru
    $fePid = $p.Id
}

"backend=$bePid`nfrontend=$fePid" | Set-Content (Join-Path $logs "pids.txt")

Start-Sleep -Seconds 8
Start-Process "http://localhost:3000"

Write-Host "Heurist started in background (no windows)."
Write-Host "  backend http://127.0.0.1:8000  (PID $bePid)"
Write-Host "  frontend http://localhost:3000  (PID $fePid)"
Write-Host "  logs: logs\backend.log / frontend.log"
Write-Host "  status: status.bat    stop: stop.bat"
