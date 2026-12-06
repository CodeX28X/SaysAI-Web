$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
Write-Host 'Installing frontend dependencies from package-lock.json...'
npm ci --prefix frontend
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$python = Join-Path $root 'backend/.venv/Scripts/python.exe'
if (-not (Test-Path $python)) {
  Write-Host 'Creating backend/.venv with Python 3.13...'
  py -3.13 -m venv backend/.venv
  if ($LASTEXITCODE -ne 0) { throw 'Python 3.13 was not available through the py launcher.' }
}
Write-Host 'Installing backend dependencies...'
& $python -m pip install -r backend/requirements.lock.txt
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host 'Setup complete. Copy backend/.env.example to backend/.env only if you need local overrides.'
