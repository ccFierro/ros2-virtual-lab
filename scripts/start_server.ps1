$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Test-Path .\.venv\Scripts\python.exe)) { throw 'Ejecute primero scripts\install_server.ps1' }
& .\.venv\Scripts\python.exe -m server.main @args
if ($LASTEXITCODE -ne 0) { throw 'El servidor terminó con error. Revise la consola y la escena cargada.' }
