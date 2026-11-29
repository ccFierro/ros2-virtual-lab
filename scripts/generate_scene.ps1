$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Test-Path .\.venv\Scripts\python.exe)) { throw 'Ejecute primero scripts\install_server.ps1' }
& .\.venv\Scripts\python.exe simulation\generate_scene.py @args
if ($LASTEXITCODE -ne 0) { throw 'Falló la generación de escena. Compruebe CoppeliaSim y ZeroMQ en 127.0.0.1:23000.' }
