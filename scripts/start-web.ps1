param(
    [string]$HostAddress = '127.0.0.1',
    [int]$Port = 8000,
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
$frontendIndex = Join-Path $projectRoot 'frontend\dist\index.html'

if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Virtual environment not found. Run .\scripts\setup.ps1 first.'
}
if (-not (Test-Path -LiteralPath $frontendIndex)) {
    Push-Location (Join-Path $projectRoot 'frontend')
    try {
        npm run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
    } finally {
        Pop-Location
    }
}

$url = "http://${HostAddress}:$Port"
if (-not $NoBrowser) {
    Start-Process $url
}

Push-Location (Join-Path $projectRoot 'backend')
try {
    & $pythonPath -m uvicorn app.main:app --host $HostAddress --port $Port
    if ($LASTEXITCODE -ne 0) { throw 'ChessAI backend exited with an error.' }
} finally {
    Pop-Location
}
