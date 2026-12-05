"""Where videos/subtitles and downloaded models are stored. Both folders can be chosen in the settings dialog.
The translation server (Ollama) is started from here too, since it has to be told where the models are."""
import atexit
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import time
import uuid
from pathlib import Path

import requests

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


OWN_PORTS = range(11500, 11510)
_own = {}  # address -> (model folder, process): servers of our own, see serve_models()


def ollama_exe():
    """The installed Ollama, or ""."""
    exe = shutil.which("ollama") or os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")
    return exe if os.path.exists(exe) else ""


# For a translation server this app starts: the same translations out of less memory. By itself it keeps old requests in
# up to 8 GB of RAM, and stores its working memory at twice the size needed. Anything already set by the user wins.
LEAN = {"LLAMA_ARG_CACHE_RAM": "0", "OLLAMA_FLASH_ATTENTION": "1", "OLLAMA_KV_CACHE_TYPE": "q8_0",
        "OLLAMA_NUM_PARALLEL": "1", "OLLAMA_MAX_LOADED_MODELS": "1"}


def _serve(env):
    return subprocess.Popen([ollama_exe(), "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _own_env(folder, url):
    return {**LEAN, **os.environ, "OLLAMA_MODELS": folder, "OLLAMA_HOST": url.split("//")[1]}


def start_ollama(url=""):
    """Run the translation server if Ollama is installed (the caller has seen that it does not answer): the usual one,
    or the one of ours at `url`. -> was it started?"""
    if not ollama_exe():
        print("Ollama not found: local translation is unavailable until it is installed.")
        return False
    if url in _own:
        folder = _own[url][0]
        _own[url] = (folder, _serve(_own_env(folder, url)))
    else:
        _serve(ollama_env())
    return True


def server_models(url):
    """Model names the server at `url` offers, or None if no Ollama answers there."""
    try:
        tags = requests.get(f"{url}/api/tags", timeout=5).json()
        names = {m["name"] for m in tags.get("models") or []}
    except Exception:  # noqa: BLE001
        return None
    return names | {n[:-7] for n in names if n.endswith(":latest")}


def _port_free(port):
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def serve_models(folder, model):
    """A translation server of our own that reads `folder`, for when the one already running looks somewhere else:
    nothing of the user's is stopped or reconfigured. -> its address, or ""."""
    if not ollama_exe():
        return ""
    for port in OWN_PORTS:
        url = f"http://127.0.0.1:{port}"
        names = server_models(url)
        if names is not None:
            if model in names or _own.get(url, ("",))[0] == folder:  # ours from before, or left by an earlier run
                _own.setdefault(url, (folder, None))
                return url
        elif _port_free(port):
            print(f"[translate] the running Ollama does not read {folder}: starting our own on port {port}", flush=True)
            _own[url] = (folder, _serve(_own_env(folder, url)))
            for _ in range(60):
                if server_models(url) is not None:
                    return url
                time.sleep(0.5)
            return ""
    return ""


def stop_own():
    """End the servers we started beside the user's, with the model runners they spawned."""
    for _folder, proc in _own.values():
        if proc and proc.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    _own.clear()


atexit.register(stop_own)


def chosen_models():
    """The translation model folder picked in the settings dialog, or ""."""
    chosen = settings.get("model_dir")
    return str(Path(chosen) / "ollama") if chosen else ""


def _app_setting():
    """The model location picked inside the Ollama program itself, or ""."""
    db = Path(os.environ.get("LOCALAPPDATA", "")) / "Ollama" / "db.sqlite"
    if not db.is_file():
        return ""
    try:
        con = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=1)
        try:
            row = con.execute("select models from settings").fetchone()
        finally:
            con.close()
    except sqlite3.Error:
        return ""
    return (row and row[0]) or ""


def model_elsewhere(model):
    """The model folder of this computer that holds `model`, or "": a server looking elsewhere says it has none."""
    name, _, tag = model.partition(":")
    for folder in (chosen_models(), os.environ.get("OLLAMA_MODELS"), _app_setting(),
                   str(Path.home() / ".ollama" / "models")):
        if folder and (Path(folder) / "manifests" / "registry.ollama.ai" / "library" / name / (tag or "latest")).is_file():
            return folder
    return ""


def ollama_env():
    """Environment for an Ollama server started by this app."""
    chosen = chosen_models()
    return {**LEAN, **os.environ, **({"OLLAMA_MODELS": chosen} if chosen else {})}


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
