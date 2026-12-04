$ErrorActionPreference = 'Stop'
$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$distExe = Join-Path $projectRoot 'dist\duckchess\duckchess.exe'
$issPath = Join-Path $PSScriptRoot 'duckchess.iss'

if (-not (Test-Path -LiteralPath $distExe)) {
    & (Join-Path $PSScriptRoot 'build-desktop.ps1')
}

$isccCandidates = @(
    'C:\Program Files (x86)\Inno Setup 6\ISCC.exe',
    'C:\Program Files\Inno Setup 6\ISCC.exe',
    (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe')
)
$iscc = $isccCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $iscc) {
    throw 'Inno Setup 6 (ISCC.exe) not found. Install via: winget install JRSoftware.InnoSetup'
}

Write-Host 'Building duckchess-Setup.exe...'
& $iscc $issPath
if ($LASTEXITCODE -ne 0) {
    throw 'Inno Setup compilation failed.'
}

$setupExe = Join-Path $projectRoot 'release\duckchess-Setup.exe'
Write-Host "Installer ready: $setupExe"
