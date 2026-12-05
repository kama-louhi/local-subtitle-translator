"""Desktop entry point: runs the local server and shows it in a native window."""
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
from pathlib import Path

import paths

LOG = paths.HOME / "data" / "app.log"
TITLE = "影片字幕翻譯"
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW


def prepare():
    LOG.parent.mkdir(parents=True, exist_ok=True)
    if getattr(sys, "frozen", False):  # windowed exe has no console: keep a log file instead
        sys.stdout = sys.stderr = open(LOG, "w", encoding="utf-8", buffering=1)
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    # with only the floating subtitles open the main window is minimized: it must keep running at full speed
    os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "--disable-background-timer-throttling "
                          "--disable-renderer-backgrounding --disable-backgrounding-occluded-windows")
    # ffmpeg / nvidia-smi / yt-dlp helpers must not flash black console windows
    original = subprocess.Popen.__init__

    def quiet(self, *args, **kwargs):
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | NO_WINDOW
        original(self, *args, **kwargs)

    subprocess.Popen.__init__ = quiet


def get_json(url, timeout=2):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.load(r)
    except Exception:  # noqa: BLE001
        return None


def start_ollama():
    if get_json("http://127.0.0.1:11434/api/version"):
        return
    exe = shutil.which("ollama") or os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")
    if Path(exe).exists():
        import storage
        subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         env=storage.ollama_env(), creationflags=NO_WINDOW)
    else:
        print("Ollama not found: local translation is unavailable until it is installed.")


def port_free(port):
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def start_server():
    """Return the app URL, reusing an already running copy (two workers must not share the data folder)."""
    port = 8765
    running = get_json(f"http://127.0.0.1:{port}/api/settings")
    if running and "engine" in running:
        return f"http://127.0.0.1:{port}"
    if not port_free(port):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
    import uvicorn

    from app import app

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(200):
        if server.started:
            return f"http://127.0.0.1:{port}"
        time.sleep(0.1)
    raise RuntimeError("本機伺服器啟動失敗")


class FloatingWindow:
    """The floating subtitles (see overlay.py); the main window steps aside meanwhile."""

    def __init__(self, main):
        self.main, self.overlay = main, None
        main.events.closed += self.close

    def open(self):
        import floating
        from overlay import Overlay

        def closed():
            if self.overlay is shown:
                self.overlay = None
                floating.closed()
                try:
                    self.main.restore()
                except Exception:  # noqa: BLE001  the main window is already going away
                    traceback.print_exc()

        shown = self.overlay = Overlay(floating.current, floating.ask, closed)
        try:
            shown.start()
        except RuntimeError:
            self.overlay = None
            raise
        self.main.minimize()

    def close(self):
        if self.overlay:
            self.overlay.stop()

    def rekey(self):
        if self.overlay:
            self.overlay.rekey()


def selftest():
    """Check that everything needed for processing was packaged. Results go to data/app.log."""
    import pipeline as P
    ok = True

    def check(name, fn):
        nonlocal ok
        try:
            print("OK  ", name, fn())
        except Exception:  # noqa: BLE001
            ok = False
            print("FAIL", name)
            traceback.print_exc()

    def whisper():
        import numpy as np
        model, dev = P._load_whisper()
        list(model.transcribe(np.zeros(16000, dtype="float32"), language="ja", vad_filter=True)[0])
        list(model.transcribe(np.zeros(16000, dtype="float32"), language="ja", vad_filter=False)[0])
        return dev

    def ffmpeg():
        subprocess.run([P.ffmpeg_exe(), "-version"], capture_output=True, check=True)
        return P.ffmpeg_dir()

    def server():
        url = start_server()
        page = urllib.request.urlopen(url, timeout=5).read()
        assert b"dlgLine" in page
        return f"{url} jobs={len(get_json(url + '/api/jobs', 10))}"

    check("data folder", lambda: P.DATA)
    check("ffmpeg", ffmpeg)
    check("readings", lambda: len(P.readings("今日はいい天気")))
    check("opencc", lambda: len(P.to_trad("软件")))
    check("yt-dlp", lambda: __import__("yt_dlp").version.__version__)
    def downloads():
        # loaded only when needed, so a packaging mistake here would first show in the middle of the user's work
        import huggingface_hub
        return huggingface_hub.snapshot_download.__name__

    check("whisper", whisper)
    check("model download", downloads)
    def ocr():
        import numpy as np
        import shots
        shots._engine()(np.full((60, 200, 3), 255, dtype=np.uint8))
        return "ready"

    check("ocr", ocr)
    check("webview", lambda: __import__("webview").__name__)
    def overlay():
        import overlay as O
        picture, _ = O.draw({"tokens": [{"o": "今日", "r": "きょう"}, {"o": "は", "r": ""}], "zh": "今天"}, 720, True, False)
        O.draw({}, 720, True, True, hover=True)
        assert picture.size[0] > 40
        return picture.size

    check("overlay", overlay)
    check("server", server)
    print("SELFTEST", "PASSED" if ok else "FAILED")
    return 0 if ok else 1


def main():
    prepare()
    try:
        if "--selftest" in sys.argv:
            code = selftest()
            sys.stdout.flush()
            os._exit(code)
        start_ollama()
        url = start_server()
        import webview

        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        main_window = webview.create_window(TITLE, url, width=1400, height=860, min_size=(900, 600),
                                            background_color="#000000", text_select=True)
        if "app" in sys.modules:  # we serve the page ourselves (not a copy that was already running)
            import floating

            floating.host = FloatingWindow(main_window)
        # not private: display preferences and playback positions survive restarts
        webview.start(private_mode=False, storage_path=str(paths.HOME / "data" / "webview"))
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, f"啟動失敗，詳細內容在： / Could not start. Details in:\n{LOG}\n\n{traceback.format_exc()[-600:]}", TITLE, 0x10)
        os._exit(1)
    if "live" in sys.modules:
        sys.modules["live"].shutdown()
    os._exit(0)  # stop the worker thread together with the window


if __name__ == "__main__":
    main()
