$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$BackendDir = Join-Path $ProjectRoot "backend"

if (-not (Test-Path $VenvPython)) {
    Write-Error "CivicX Python virtual environment not found at: $VenvPython"
    exit 1
}

$existing = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($existing) {
    foreach ($conn in $existing) {
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$($conn.OwningProcess)" -ErrorAction SilentlyContinue
        Write-Error ("Port 8000 is already occupied by PID {0} ({1}): {2}" -f $conn.OwningProcess, $proc.Name, $proc.CommandLine)
    }
    exit 1
}

Write-Host "Starting CivicX FastAPI backend at http://127.0.0.1:8000 (Swagger: http://127.0.0.1:8000/docs)..." -ForegroundColor Cyan
Set-Location $ProjectRoot
& $VenvPython -m uvicorn app.main:app --app-dir $BackendDir --host 127.0.0.1 --port 8000 --reload
