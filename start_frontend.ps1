$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
$FrontendDir = Join-Path $ProjectRoot "frontend"
$NodeModulesDir = Join-Path $FrontendDir "node_modules"

if (-not (Test-Path $NodeModulesDir)) {
    Write-Error "CivicX frontend node_modules not found at: $NodeModulesDir. Run 'npm install' inside '$FrontendDir'."
    exit 1
}

$existing = Get-NetTCPConnection -LocalPort 5174 -State Listen -ErrorAction SilentlyContinue
if ($existing) {
    foreach ($conn in $existing) {
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$($conn.OwningProcess)" -ErrorAction SilentlyContinue
        Write-Error ("Port 5174 is already occupied by PID {0} ({1}): {2}" -f $conn.OwningProcess, $proc.Name, $proc.CommandLine)
    }
    exit 1
}

Write-Host "Starting CivicX frontend at http://localhost:5174 (strictPort enabled)..." -ForegroundColor Cyan
Set-Location $FrontendDir
npm.cmd run dev:civicx
