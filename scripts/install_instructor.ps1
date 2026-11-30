$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Test-Path '.venv\Scripts\python.exe')) { python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install -r server\requirements.txt 'pyinstaller>=6.0,<7' 'Pillow>=11,<13'
if ($LASTEXITCODE -ne 0) { throw 'Falló la instalación Python' }
Set-Location instructor_app
npm.cmd ci --no-audit --no-fund
if ($LASTEXITCODE -ne 0) { throw 'Falló npm ci' }
Set-Location $root
& .\.venv\Scripts\python.exe scripts\generate_instructor_icon.py
Write-Host 'Dependencias de desarrollo listas.'
