# Sets up everything the program needs. Safe to run again.
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$venvPython = Join-Path $root ".venv\Scripts\python.exe"

function Find-Python {  # a Python 3.10 - 3.13 (newer ones may lack some packages), or $null
    $check = "import sys, platform; print(sys.executable); sys.exit(not ((3, 10) <= sys.version_info[:2] <= (3, 13) and sys.maxsize > 2**32 and platform.machine() == 'AMD64'))"
    $tries = @(@("py", "-3.10"), @("py", "-3.12"), @("py", "-3.11"), @("py", "-3.13"), @("python"),
               @("$env:LOCALAPPDATA\Programs\Python\Python310\python.exe"))
    foreach ($t in $tries) {
        if (-not (Get-Command $t[0] -ErrorAction SilentlyContinue)) { continue }
        $rest = @($t | Select-Object -Skip 1)
        $found = & $t[0] @rest -c $check 2>$null
        if ($LASTEXITCODE -eq 0 -and $found) { return "$found".Trim() }
    }
    return $null
}
. (Join-Path $PSScriptRoot "stamp.ps1")
function Stop-Setup($message) {
    Write-Host ""
    Write-Host "安裝沒有完成 / Setup failed: $message" -ForegroundColor Red
    exit 1
}
$hasWinget = [bool](Get-Command winget -ErrorAction SilentlyContinue)

Write-Host "===== 影片字幕翻譯：自動安裝環境 / Video Subtitle Translator setup =====" -ForegroundColor Cyan
if ($root.Length -gt 90) { Write-Host "注意：程式資料夾的路徑太長，安裝可能失敗；建議移到較短的位置（例如 C:\yt-translator）。 / The folder path is very long; if setup fails, move it somewhere shorter." -ForegroundColor Yellow }
$free = (Get-Item -LiteralPath $root).PSDrive.Free
if ($free -and $free -lt 12GB -and -not (Test-Path $venvPython)) { Write-Host ("注意：這個磁碟只剩 {0:N0} GB，套件和模型合計約需 12 GB。 / Only {0:N0} GB free on this drive; about 12 GB is needed." -f ($free / 1GB)) -ForegroundColor Yellow }
Write-Host "[1/3] 檢查 / Checking Python"
if (Test-Path $venvPython) {  # an environment copied from another computer, or whose Python is gone, cannot be used
    & $venvPython -c "pass" 2>$null
    if ($LASTEXITCODE -ne 0) { Write-Host "舊的環境不能用，重新建立 / The old environment does not run: making a new one"; Remove-Item -LiteralPath (Join-Path $root ".venv") -Recurse -Force }
}
if (-not (Test-Path $venvPython)) {
    $python = Find-Python
    if (-not $python) {
        if (-not $hasWinget) { Stop-Setup "沒有 winget。請到 https://www.python.org/downloads/ 安裝 Python 3.10～3.13，再執行一次。 / winget not found: install Python 3.10-3.13, then run again." }
        Write-Host "沒有合適的 Python，正在用 winget 安裝 Python 3.10… / Installing Python 3.10 with winget..."
        winget install -e --id Python.Python.3.10 --scope user --accept-package-agreements --accept-source-agreements
        $python = Find-Python
        if (-not $python) { Stop-Setup "Python 裝好後還找不到，請關掉視窗再執行一次。 / Python not found yet: close this window and run again." }
    }
    Write-Host "使用 / Using $python"
    & $python -m venv .venv
    if ($LASTEXITCODE -ne 0) { Stop-Setup "建立虛擬環境失敗。 / Could not create the virtual environment." }
}

Write-Host "[2/3] 安裝程式套件（檔案很大，請耐心等） / Installing packages (large, please wait)"
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -eq 0) { & $venvPython -m pip install --upgrade yt-dlp }  # YouTube changes often: always the newest
if ($LASTEXITCODE -ne 0) { Stop-Setup "套件安裝失敗，請看上面的訊息（多半是網路問題，可以再執行一次）。 / Package installation failed (often the network); run again." }

$load = "import fastapi, uvicorn, multipart, faster_whisper, ctranslate2, onnxruntime, yt_dlp, pykakasi, opencc, rapidocr, imageio_ffmpeg"
& $venvPython -c $load
if ($LASTEXITCODE -ne 0 -and $hasWinget) {  # most often the Visual C++ runtime is missing
    Write-Host "安裝 Visual C++ 執行階段… / Installing the Visual C++ runtime..."
    winget install -e --id Microsoft.VCRedist.2015+.x64 --accept-package-agreements --accept-source-agreements
    & $venvPython -c $load
}
if ($LASTEXITCODE -ne 0) { Stop-Setup "套件裝好了但載入失敗，請看上面的訊息。缺少 DLL 時請安裝 https://aka.ms/vs/17/release/vc_redist.x64.exe 後再執行一次。 / Packages do not load; if a DLL is missing, install the Visual C++ runtime from that address, then run again." }

Write-Host "[3/3] 檢查 / Checking Ollama (local translation)"
$ollama = (Get-Command ollama -ErrorAction SilentlyContinue) -or (Test-Path "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe")
if (-not $ollama) {
    if ($hasWinget -and (Read-Host "要自動安裝 Ollama 嗎？只用 Google Gemini 可以選 n / Install Ollama? Choose n if you only use Gemini (Y/n)") -notmatch "^[nN]") {
        winget install -e --id Ollama.Ollama --accept-package-agreements --accept-source-agreements
    } else {
        Write-Host "需要本機翻譯時，請到 https://ollama.com 下載安裝。 / For local translation install it from https://ollama.com" -ForegroundColor Yellow
    }
}

Set-Content -Path ".venv\installed.ok" -Value (Get-PackageStamp)
Write-Host ""
Write-Host "安裝完成。第一次處理影片會下載模型（數 GB），存放資料夾可在程式的「設定」裡指定。 / Done. The first video downloads the models (several GB)." -ForegroundColor Green
exit 0
