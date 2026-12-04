$ErrorActionPreference = 'Stop'
$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Virtual environment not found. Run .\scripts\setup.ps1 first.'
}

Push-Location (Join-Path $projectRoot 'backend')
try {
    & $pythonPath -m app.demo_board
    if ($LASTEXITCODE -ne 0) { throw 'Demo board exited with an error.' }
} finally {
    Pop-Location
}

