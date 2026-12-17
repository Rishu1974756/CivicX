$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot

$isCivicXBackend = $false
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 2 -ErrorAction Stop
    if ($health.app -eq "CivicX API") { $isCivicXBackend = $true }
} catch {}

$stopped = 0
foreach ($port in 8000, 5174) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($conn in $conns) {
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$($conn.OwningProcess)" -ErrorAction SilentlyContinue
        $matchesCmd = $proc -and ($proc.CommandLine -like "*one click report*" -or $proc.CommandLine -like "*dev:civicx*")
        $matchesBackend = ($port -eq 8000) -and $isCivicXBackend
        if ($proc -and ($matchesCmd -or $matchesBackend)) {
            Write-Host ("Stopping CivicX PID {0} on port {1}..." -f $proc.ProcessId, $port) -ForegroundColor Yellow
            & taskkill.exe /PID $proc.ProcessId /T /F 2>&1 | Out-Null
            $stopped++
        } elseif ($proc) {
            Write-Host ("Skipping unrelated process PID {0} ({1}) on port {2}." -f $proc.ProcessId, $proc.Name, $port) -ForegroundColor DarkGray
        }
    }
}

if ($stopped -eq 0) {
    Write-Host "No running CivicX processes detected on ports 8000 or 5174." -ForegroundColor Cyan
} else {
    Write-Host ("Stopped {0} CivicX process tree(s)." -f $stopped) -ForegroundColor Green
}
