$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$failed = $false
function Invoke-Check([string]$Name, [scriptblock]$Command) {
  Write-Host "`n== $Name ==" -ForegroundColor Cyan
  & $Command
  if ($LASTEXITCODE -ne 0) { $script:failed = $true; Write-Host "$Name failed (exit $LASTEXITCODE)" -ForegroundColor Red }
  else { Write-Host "$Name passed" -ForegroundColor Green }
}
Invoke-Check 'TypeScript validation' { npm --prefix frontend run typecheck }
Invoke-Check 'Frontend lint' { npm --prefix frontend run lint }
Invoke-Check 'Frontend production build' { npm --prefix frontend run build }
$python = Join-Path $root 'backend/.venv/Scripts/python.exe'
if (Test-Path $python) { Push-Location (Join-Path $root 'backend'); try { Invoke-Check 'Backend tests' { & $python -m pytest tests -q } } finally { Pop-Location } }
else { Write-Host 'Backend tests skipped: run .\scripts\setup.ps1 first.' -ForegroundColor Red; $failed = $true }
if ($failed) { exit 1 }
