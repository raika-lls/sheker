$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
    $pythonCandidates = @(Get-ChildItem -Path "$env:LOCALAPPDATA\Python\pythoncore-*\python.exe" -ErrorAction SilentlyContinue)
    if ($pythonCandidates.Count -gt 0) { & $pythonCandidates[-1].FullName -m venv .venv }
    else { py -3 -m venv .venv }
    if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.11 or later, then restart.' }
}
$previousErrorAction = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
& $venvPython -c 'import flask, waitress' 2>$null
$dependencyStatus = $LASTEXITCODE
$ErrorActionPreference = $previousErrorAction
if ($dependencyStatus -ne 0) {
    & $venvPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}
& $venvPython -m scripts.bootstrap
if ($LASTEXITCODE -ne 0) { throw 'Database initialization failed.' }
Start-Process -FilePath 'notepad.exe' -ArgumentList (Join-Path $PSScriptRoot 'instance\admin-access.txt')
Start-Process 'http://127.0.0.1:5000/'
& $venvPython app.py
