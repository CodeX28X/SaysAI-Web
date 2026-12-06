param([int]$FrontendPort = 5173, [int]$BackendPort = 8000)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
function Test-PortFree([int]$Port) {
  $listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Select-Object -First 1
  return $null -eq $listener
}
if (-not (Test-PortFree $FrontendPort)) { throw "Port $FrontendPort is already in use. Stop or reconfigure that service, then retry. No process was terminated." }
if (-not (Test-PortFree $BackendPort)) { throw "Port $BackendPort is already in use. Stop or reconfigure that service, then retry. No process was terminated." }
$python = Join-Path $root 'backend/.venv/Scripts/python.exe'
if (-not (Test-Path $python)) { throw 'Backend environment not found. Run .\scripts\setup.ps1 first.' }
if (-not (Test-Path (Join-Path $root 'frontend/node_modules'))) { throw 'Frontend dependencies not found. Run .\scripts\setup.ps1 first.' }
$seedPython = Join-Path $root 'backend/.venv/Scripts/python.exe'
Write-Host 'Applying database migrations and ensuring fictional demo records are seeded...'
Push-Location (Join-Path $root 'backend')
try { & $seedPython -m app.db.seed; if ($LASTEXITCODE -ne 0) { throw 'Migration or demo seed failed.' } } finally { Pop-Location }
$backendCommand = "Set-Location '$root\backend'; & '$python' -m uvicorn app.main:app --host 127.0.0.1 --port $BackendPort"
$frontendCommand = "Set-Location '$root'; npm --prefix frontend run dev -- --port $FrontendPort"
Start-Process pwsh -WindowStyle Hidden -ArgumentList @('-NoProfile','-Command',$backendCommand) | Out-Null
Start-Process pwsh -WindowStyle Hidden -ArgumentList @('-NoProfile','-Command',$frontendCommand) | Out-Null
Start-Sleep -Seconds 2
Write-Host "Frontend: http://127.0.0.1:$FrontendPort"
Write-Host "Backend:  http://127.0.0.1:$BackendPort"
Write-Host "Health:   http://127.0.0.1:$BackendPort/api/health"
