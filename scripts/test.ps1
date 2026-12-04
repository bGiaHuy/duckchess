$ErrorActionPreference = 'Stop'
$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Virtual environment not found. Run .\scripts\setup.ps1 first.'
}

Push-Location (Join-Path $projectRoot 'backend')
try {
    & $pythonPath -m compileall -q app
    if ($LASTEXITCODE -ne 0) { throw 'Python compile check failed.' }
    & $pythonPath -c "from app.desktop.main import DesktopMainWindow; from app.demo_board import DemoBoardWindow"
    if ($LASTEXITCODE -ne 0) { throw 'Desktop import check failed.' }
    & $pythonPath -m pytest
    if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed.' }
} finally {
    Pop-Location
}

Push-Location (Join-Path $projectRoot 'frontend')
try {
    npm run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
} finally {
    Pop-Location
}

