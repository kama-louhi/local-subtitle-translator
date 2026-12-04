"""Where videos/subtitles and downloaded models are stored. Both folders can be chosen in the settings dialog."""
import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path

import paths
import settings

DEFAULT_DATA = paths.HOME / "data" / "jobs"


def _usable(folder):
    """Create the folder and prove a file can be written there."""
    folder.mkdir(parents=True, exist_ok=True)
    probe = folder / f".write-test-{uuid.uuid4().hex[:6]}"
    probe.write_text("ok")
    probe.unlink()
    return folder


def startup_data_dir():
    """-> (folder, warning). Falls back to the default if the chosen one is gone (unplugged drive, etc.)."""
    chosen = settings.get("data_dir")
    if chosen:
        try:
            return _usable(Path(chosen)), ""
        except OSError as e:
            return _usable(DEFAULT_DATA), f"指定的資料夾無法使用（{e}），暫時改用預設資料夾。"
    return _usable(DEFAULT_DATA), ""


def check_folder(text, current=None):
    """Turn what the user typed into a writable absolute folder, or raise ValueError."""
    folder = Path(os.path.expandvars(text.strip().strip('"')))
    if not folder.is_absolute():
        raise ValueError("請輸入完整路徑，例如 E:\\影片字幕")
    folder = folder.resolve()
    if current and (current.resolve() in folder.parents or folder in current.resolve().parents):
        raise ValueError("新舊資料夾不能互相包在一起，請選另一個資料夾。")  # checked before creating anything
    try:
        return _usable(folder)
    except OSError as e:
        raise ValueError(f"這個資料夾不能寫入：{e}")


def copy_library(old, new):
    """Copy every video folder from old to new (all or nothing). Returns the source folders that were copied."""
    sources = [p.parent for p in old.glob("*/job.json")]
    clash = [s.name for s in sources if (new / s.name).exists()]
    if clash:
        raise ValueError(f"新資料夾裡已經有同名的影片資料夾（{clash[0]}），請換一個空的資料夾。")
    made = []
    try:
        for src in sources:
            dst = new / src.name
            made.append(dst)
            shutil.copytree(src, dst)
            info = dst / "job.json"
            job = json.loads(info.read_text(encoding="utf-8"))
            media = job.get("media")
            if media and Path(media).parent.resolve() == src.resolve():  # files elsewhere stay where they are
                job["media"] = str(dst / Path(media).name)
                info.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        for dst in made:
            shutil.rmtree(dst, ignore_errors=True)
        raise ValueError(f"搬移失敗，原本的影片沒有動：{e}")
    return sources


def whisper_root():
    """Download folder for the speech model; None = the Hugging Face default (or HF_HOME)."""
    chosen = settings.get("model_dir")
    return str(Path(chosen) / "whisper") if chosen else None


def ollama_env():
    """Environment for an Ollama server started by this app."""
    chosen = settings.get("model_dir")
    return {**os.environ, "OLLAMA_MODELS": str(Path(chosen) / "ollama")} if chosen else None


def pick_folder(initial=""):
    """Native Windows folder chooser on this computer. Returns "" if cancelled."""
    script = (
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
        "Add-Type -AssemblyName System.Windows.Forms;"
        "$o=New-Object System.Windows.Forms.Form -Property @{TopMost=$true};"
        "$d=New-Object System.Windows.Forms.FolderBrowserDialog;"
        "if($env:YTT_PICK -and (Test-Path -LiteralPath $env:YTT_PICK)){$d.SelectedPath=$env:YTT_PICK};"
        "if($d.ShowDialog($o) -eq 'OK'){[Console]::Write($d.SelectedPath)}"
    )
    r = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", script], capture_output=True,
                       env={**os.environ, "YTT_PICK": initial}, timeout=600)
    if r.returncode != 0:
        raise RuntimeError("打不開資料夾選擇視窗，請直接把路徑貼到格子裡。")
    return r.stdout.decode("utf-8", "replace").strip().lstrip("\ufeff")
