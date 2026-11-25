# Heurist status
$ErrorActionPreference = "SilentlyContinue"

foreach ($port in 8000, 3000) {
    $name = if ($port -eq 8000) { "backend  (8000)" } else { "frontend (3000)" }
    $c = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($c) {
        Write-Host "$name : running  PID $($c[0].OwningProcess)"
    } else {
        Write-Host "$name : stopped"
    }
}
