param(
    [switch]$SkipStockfish,
    [switch]$SkipFrontend
)

$ErrorActionPreference = 'Stop'
$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$venvPath = Join-Path $projectRoot '.venv'
$pythonPath = Join-Path $venvPath 'Scripts\python.exe'

if (-not (Test-Path -LiteralPath $pythonPath)) {
    Write-Host 'Creating Python virtual environment...'
    python -m venv $venvPath
}

Write-Host 'Installing backend dependencies...'
& $pythonPath -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'Failed to upgrade pip.' }
& $pythonPath -m pip install -e "$(Join-Path $projectRoot 'backend')[dev]"
if ($LASTEXITCODE -ne 0) { throw 'Failed to install backend dependencies.' }

if (-not $SkipStockfish) {
    & (Join-Path $PSScriptRoot 'install-stockfish.ps1')
}

if (-not $SkipFrontend) {
    Write-Host 'Installing and building frontend...'
    Push-Location (Join-Path $projectRoot 'frontend')
    try {
        npm install
        if ($LASTEXITCODE -ne 0) { throw 'npm install failed.' }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
    } finally {
        Pop-Location
    }
}

Write-Host ''
Write-Host 'Setup complete. Run: .\scripts\start.ps1'

