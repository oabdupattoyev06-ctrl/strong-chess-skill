# Installs what engine.py needs on Windows: python-chess and a Stockfish binary.
# Usage:  powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
$ErrorActionPreference = "Stop"

# ---- python-chess
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = (Get-Command python3 -ErrorAction SilentlyContinue).Source }
if (-not $py) { Write-Error "Python not found. Install Python 3 first."; exit 1 }
& $py -m pip install -q chess
& $py -c "import chess" ; if (-not $?) { Write-Error "Could not install python-chess"; exit 1 }
"python-chess ready."

# ---- Stockfish
$dest = "$env:USERPROFILE\stockfish"
$exe  = "$dest\stockfish.exe"

function Test-Sf($p) { return ($p -and (Test-Path $p)) }

if (Test-Sf $env:STOCKFISH_PATH) { "Stockfish already set via STOCKFISH_PATH."; exit 0 }
if (Test-Sf $exe)                { "Stockfish already installed at $exe"; exit 0 }
if (Get-Command stockfish -ErrorAction SilentlyContinue) { "Stockfish already on PATH."; exit 0 }

# winget / scoop if available, otherwise the official release zip
$done = $false
if (Get-Command winget -ErrorAction SilentlyContinue) {
  try { winget install --id Stockfish.Stockfish -e --accept-package-agreements --accept-source-agreements | Out-Null
        if (Get-Command stockfish -ErrorAction SilentlyContinue) { $done = $true } } catch {}
}
if (-not $done -and (Get-Command scoop -ErrorAction SilentlyContinue)) {
  try { scoop install stockfish | Out-Null
        if (Get-Command stockfish -ErrorAction SilentlyContinue) { $done = $true } } catch {}
}

if (-not $done) {
  "Downloading the official Stockfish release for Windows (~78 MB)..."
  $arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "arm64-universal" } else { "x86-64-universal" }
  $rel  = Invoke-RestMethod "https://api.github.com/repos/official-stockfish/Stockfish/releases/latest" `
            -Headers @{ "User-Agent" = "chess-stockfish-skill" }
  $asset = $rel.assets | Where-Object { $_.name -eq "stockfish-windows-$arch.zip" } | Select-Object -First 1
  if (-not $asset) { Write-Error "No Windows asset in release $($rel.tag_name)"; exit 1 }
  New-Item -ItemType Directory -Force $dest | Out-Null
  $zip = "$env:TEMP\stockfish-$($rel.tag_name).zip"
  Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $zip -UseBasicParsing
  $tmp = "$env:TEMP\stockfish-extract-$($rel.tag_name)"
  Expand-Archive -Path $zip -DestinationPath $tmp -Force
  $bin = Get-ChildItem -Recurse $tmp -Filter "stockfish*.exe" | Select-Object -First 1
  if (-not $bin) { Write-Error "No stockfish.exe inside the archive"; exit 1 }
  Copy-Item $bin.FullName $exe -Force
  Get-ChildItem -Recurse $tmp -Filter "*.nnue" -ErrorAction SilentlyContinue |
    ForEach-Object { Copy-Item $_.FullName $dest -Force }
  Remove-Item $zip, $tmp -Recurse -Force -ErrorAction SilentlyContinue
  "Stockfish $($rel.tag_name) installed at $exe"
}

& $py (Join-Path $PSScriptRoot "engine.py") --engine-info
