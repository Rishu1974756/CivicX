$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot

Write-Host "CivicX Project Root: $ProjectRoot" -ForegroundColor Green

foreach ($portCheck in @(@{ Port = 8000; Name = "Backend" }, @{ Port = 5174; Name = "Frontend" })) {
    $portNum = $portCheck.Port
    $existing = Get-NetTCPConnection -LocalPort $portNum -State Listen -ErrorAction SilentlyContinue
    if ($existing) {
        foreach ($conn in $existing) {
            $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$($conn.OwningProcess)" -ErrorAction SilentlyContinue
            Write-Error ("Port {0} ({1}) is already occupied by PID {2} ({3}): {4}" -f $portNum, $portCheck.Name, $conn.OwningProcess, $proc.Name, $proc.CommandLine)
        }
        exit 1
    }
}

$backendScript = Join-Path $ProjectRoot "start_backend.ps1"
$frontendScript = Join-Path $ProjectRoot "start_frontend.ps1"

Start-Process powershell -WorkingDirectory $ProjectRoot -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-File", $backendScript)
Start-Process powershell -WorkingDirectory (Join-Path $ProjectRoot "frontend") -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-File", $frontendScript)

Write-Host "Launched CivicX backend (http://127.0.0.1:8000) and frontend (http://localhost:5174) in dedicated terminals." -ForegroundColor Cyan
