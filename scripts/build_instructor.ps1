$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Test-Path '.venv\Scripts\python.exe')) { throw 'Ejecute primero scripts\install_instructor.ps1' }
& .\.venv\Scripts\python.exe scripts\generate_instructor_icon.py
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onedir --name ros2-lab-backend --distpath dist-backend --workpath build-backend --paths $root --collect-submodules websockets --collect-submodules coppeliasim_zmqremoteapi_client scripts\backend_entry.py
if ($LASTEXITCODE -ne 0) { throw 'Falló PyInstaller' }
Set-Location instructor_app
npm.cmd run package:win
if ($LASTEXITCODE -ne 0) { throw 'Falló electron-builder' }
Write-Host 'Artefactos en instructor_app\release'
