# Starts the program; installs the environment first if needed.
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$venvPython = Join-Path $root ".venv\Scripts\python.exe"
$env:PYTHONPATH = Join-Path $root "app"

. (Join-Path $PSScriptRoot "stamp.ps1")
$ready = $false
if (Test-Path ".venv\installed.ok") {
    $ready = "$(Get-Content -LiteralPath '.venv\installed.ok' -Raw)".Trim() -eq (Get-PackageStamp)
    if (-not $ready) { Write-Host "套件清單更新了 / The package list has changed" }
} elseif (Test-Path $venvPython) {  # an environment made by hand counts too
    & $venvPython -c "import fastapi, uvicorn, multipart, faster_whisper, yt_dlp, pykakasi, opencc, rapidocr, imageio_ffmpeg" 2>$null
    $ready = $LASTEXITCODE -eq 0
}
if ($ready) { & $venvPython -c "pass" 2>$null; $ready = $LASTEXITCODE -eq 0 }
if (-not $ready) {
    Write-Host "先自動安裝環境… / Setting up first..."
    & (Join-Path $PSScriptRoot "setup.ps1")
    if ($LASTEXITCODE -ne 0) { exit 1 }
}

# start Ollama if it is installed and not running (uses the model folder chosen in the settings)
& $venvPython -c "import desktop; desktop.start_ollama()"

# already running: just show it. Taken by some other program: use the next free port
try { $running = [bool](Invoke-RestMethod "http://127.0.0.1:8765/api/settings" -TimeoutSec 2).engine } catch { $running = $false }
if ($running) { Start-Process "http://localhost:8765"; exit 0 }
function Test-Port($number) {
    try { $listener = New-Object Net.Sockets.TcpListener([Net.IPAddress]::Loopback, $number); $listener.Start(); $listener.Stop(); return $true } catch { return $false }
}
$port = 8765
while (-not (Test-Port $port) -and $port -lt 8790) { $port++ }
Start-Process "http://localhost:$port"
& $venvPython -m uvicorn app:app --app-dir app --host 127.0.0.1 --port $port
exit $LASTEXITCODE
