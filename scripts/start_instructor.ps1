$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $root 'instructor_app')
Remove-Item Env:ELECTRON_RUN_AS_NODE,Env:CHROME_CRASHPAD_PIPE_NAME -ErrorAction SilentlyContinue
npm.cmd run dev
if ($LASTEXITCODE -ne 0) { throw 'No se pudo iniciar Instructor Console' }
