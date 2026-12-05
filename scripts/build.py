"""Build dist\\YTTranslator\\YTTranslator.exe  (run: .venv\\Scripts\\python.exe scripts\\build.py)"""
import site
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
args = [str(APP / "desktop.py"), "--paths", str(APP), "--name", "YTTranslator", "--noconsole", "--noconfirm", "--clean",
        "--icon", str(ROOT / "assets" / "app.ico"),
        "--distpath", str(ROOT / "dist"), "--workpath", str(ROOT / "build"), "--specpath", str(ROOT / "build"),
        "--add-data", f"{APP / 'static'};static"]
for pkg in ("faster_whisper", "ctranslate2", "pykakasi", "opencc", "yt_dlp", "imageio_ffmpeg", "webview", "rapidocr"):
    args += ["--collect-all", pkg]
for pkg in ("uvicorn",):
    args += ["--collect-submodules", pkg]
for mod in ("app", "multipart", "gemini", "settings", "shots", "storage", "progress", "live", "floating", "overlay", "cv2"):
    args += ["--hidden-import", mod]
# CUDA runtime from the nvidia-* wheels (Whisper on the GPU)
for sp in site.getsitepackages():
    for d in Path(sp, "nvidia").glob("*/bin"):
        args += ["--add-binary", f"{d / '*.dll'};nvidia/{d.parent.name}/bin"]
PyInstaller.__main__.run(args)
