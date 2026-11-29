$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
function Test-Python312($command, $arguments) {
    try {
        $version = & $command @arguments --version 2>$null
        return ($LASTEXITCODE -eq 0 -and $version -match '^Python 3\.12\.')
    } catch { return $false }
}
if (Test-Python312 'py' @('-3.12')) {
    $python = 'py'; $prefix = @('-3.12')
} elseif (Test-Python312 'python' @()) {
    $python = 'python'; $prefix = @()
} else {
    throw 'Instale Python 3.12 para Windows y agregue py.exe o python.exe al PATH.'
}
& $python @prefix -m venv .venv
if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear .venv' }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'No se pudo actualizar pip' }
& .\.venv\Scripts\python.exe -m pip install -r server\requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'No se pudieron instalar las dependencias' }
Write-Host 'Servidor instalado en .venv'
