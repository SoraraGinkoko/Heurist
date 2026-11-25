# Heurist stop: kill by port (catches node child) + pids.txt fallback.
$ErrorActionPreference = "SilentlyContinue"

$root = $PSScriptRoot
$logs = Join-Path $root "logs"

foreach ($port in 8000, 3000) {
    $ids = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($procId in $ids) {
        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
        Write-Host "  stopped port $port (PID $procId)"
    }
}

$pidsFile = Join-Path $logs "pids.txt"
if (Test-Path $pidsFile) {
    Get-Content $pidsFile | ForEach-Object {
        if ($_ -match '=(\d+)$') {
            Stop-Process -Id $Matches[1] -Force -ErrorAction SilentlyContinue
        }
    }
    Remove-Item $pidsFile -ErrorAction SilentlyContinue
}

Write-Host "Heurist stopped."
