param(
    [string]$Destination = (Join-Path $PSScriptRoot '..\tools\stockfish')
)

$ErrorActionPreference = 'Stop'
$destinationPath = [System.IO.Path]::GetFullPath($Destination)
$existing = Get-ChildItem -LiteralPath $destinationPath -Filter 'stockfish*.exe' -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
if ($existing) {
    Write-Host "Stockfish already installed: $($existing.FullName)"
    exit 0
}

New-Item -ItemType Directory -Force -Path $destinationPath | Out-Null
$headers = @{ 'User-Agent' = 'ChessAI-Setup' }
$release = Invoke-RestMethod -Uri 'https://api.github.com/repos/official-stockfish/Stockfish/releases/latest' -Headers $headers
$asset = $release.assets | Where-Object { $_.name -eq 'stockfish-windows-x86-64-universal.zip' } | Select-Object -First 1
if (-not $asset) {
    $asset = $release.assets | Where-Object { $_.name -match '^stockfish-windows-x86-64.*\.zip$' } | Select-Object -First 1
}
if (-not $asset) {
    throw 'No compatible Windows x86-64 Stockfish archive was found in the latest official release.'
}

$archive = Join-Path ([System.IO.Path]::GetTempPath()) $asset.name
try {
    Write-Host "Downloading Stockfish $($release.tag_name)..."
    Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $archive -Headers $headers
    Expand-Archive -LiteralPath $archive -DestinationPath $destinationPath -Force
} finally {
    Remove-Item -LiteralPath $archive -Force -ErrorAction SilentlyContinue
}

$binary = Get-ChildItem -LiteralPath $destinationPath -Filter 'stockfish*.exe' -Recurse | Select-Object -First 1
if (-not $binary) {
    throw 'The Stockfish archive was extracted but no executable was found.'
}
Write-Host "Installed Stockfish: $($binary.FullName)"
Write-Host 'Stockfish is GPLv3 software. Its license and source information are included in the downloaded release.'

