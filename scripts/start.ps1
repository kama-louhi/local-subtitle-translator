# Starts the program; installs the environment first if needed.
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$venvPython = Join-Path $root ".venv\Scripts\python.exe"
$env:PYTHONPATH = Join-Path $root "app"

$ready = Test-Path ".venv\installed.ok"
if (-not $ready -and (Test-Path $venvPython)) {  # an environment made by hand counts too
    & $venvPython -c "import fastapi, uvicorn, multipart, faster_whisper, yt_dlp, pykakasi, opencc, rapidocr, imageio_ffmpeg" 2>$null
    $ready = $LASTEXITCODE -eq 0
}
if (-not $ready) {
    Write-Host "第一次使用，先自動安裝環境… / First run: setting up..."
    & (Join-Path $PSScriptRoot "setup.ps1")
    if ($LASTEXITCODE -ne 0) { exit 1 }
}

# start Ollama if it is installed and not running (uses the model folder chosen in the settings)
& $venvPython -c "import desktop; desktop.start_ollama()"

Start-Process "http://localhost:8765"
& $venvPython -m uvicorn app:app --app-dir app --host 127.0.0.1 --port 8765
exit $LASTEXITCODE
