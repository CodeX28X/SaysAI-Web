$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'backend/.venv/Scripts/python.exe'
if (-not (Test-Path $python)) { throw 'Backend environment not found. Run .\scripts\setup.ps1 first.' }
$previousPythonIoEncoding = $env:PYTHONIOENCODING
$env:PYTHONIOENCODING = 'utf-8'
Push-Location (Join-Path $root 'backend')
try {
  & $python -m app.db.pitch_demo
  if ($LASTEXITCODE -ne 0) { throw 'Pitch demo preparation failed. Existing records were not reset.' }
}
finally {
  Pop-Location
  $env:PYTHONIOENCODING = $previousPythonIoEncoding
}
