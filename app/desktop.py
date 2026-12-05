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
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

import paths

LOG = paths.HOME / "data" / "app.log"
TITLE = "Subtitle Translator"
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW


def prepare():
    LOG.parent.mkdir(parents=True, exist_ok=True)
    if getattr(sys, "frozen", False):  # windowed exe has no console: keep a log file instead
        sys.stdout = sys.stderr = open(LOG, "w", encoding="utf-8", buffering=1)
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    # the main window may be minimized or covered while the floating subtitles are open: it must keep running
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
    if not get_json("http://127.0.0.1:11434/api/version"):
        import storage
        storage.start_ollama()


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


PLACE = paths.HOME / "data" / "pipwindow.json"  # where the small picture window was left, and how wide


def saved_place(screens):
    """-> {x, y, width} of the small window as it was last left, without x / y if that spot is on no screen now."""
    try:
        place = {k: int(v) for k, v in json.loads(PLACE.read_text(encoding="utf-8")).items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}
    x, y, width = place.get("x"), place.get("y"), place.get("width", 480)
    if x is None or y is None or not any(s.x - width // 2 <= x <= s.x + s.width - width // 2
                                         and s.y <= y <= s.y + s.height - 60 for s in screens):
        place.pop("x", None)
        place.pop("y", None)
    return place


def save_place(place):
    try:
        PLACE.parent.mkdir(parents=True, exist_ok=True)
        PLACE.write_text(json.dumps(place), encoding="utf-8")
    except OSError:
        traceback.print_exc()


class FloatingWindow:
    """The floating subtitles (see overlay.py). Opening and closing them leaves the main window as it is."""

    def __init__(self, main, home):
        self.main, self.home, self.overlay, self.small = main, home, None, None
        main.events.closed += self.close
        main.events.closed += self.close_video

    def open_video(self, width, height):
        """A window without frame or title, on top, for the picture alone."""
        import webview

        import floating

        self.close_video()
        window = None
        place = saved_place(webview.screens)
        if place.get("width"):
            wide = max(260, min(place["width"], 1600))
            width, height = wide, max(100, round(wide * height / width))
        spot = {k: place[k] for k in ("x", "y") if k in place}
        self.place = {**spot, "width": width}

        class Asks:  # what the page in it may ask of its window
            def close(_):
                window.destroy()

            def resize(_, w, h):
                window.resize(max(260, min(int(w), 1600)), max(100, min(int(h), 1600)))

        window = self.small = webview.create_window("子母畫面", self.home + "/static/pip.html", js_api=Asks(), width=width,
                                                    height=height, min_size=(260, 100), frameless=True, easy_drag=False,
                                                    on_top=True, background_color="#000000", **spot)

        def moved(x, y):
            if x > -30000 and y > -30000:  # not the far-away spot of a minimized window
                self.place.update(x=int(x), y=int(y))

        def resized(w, _h):
            if w >= 260:
                self.place["width"] = int(w)

        window.events.moved += moved
        window.events.resized += resized

        def closed():
            if self.small is window:
                self.small = None
                save_place(self.place)
                floating.video_closed()

        window.events.closed += closed
        window.events.shown += lambda: window.resize(width, height)  # without a frame it starts out a little small

    def close_video(self):
        import floating

        window, self.small = self.small, None
        if window:
            save_place(self.place)
            floating.video_closed()
            window.destroy()

    def open(self):
        import floating
        from overlay import Overlay

        def closed():
            if self.overlay is shown:
                self.overlay = None
                floating.closed()

        shown = self.overlay = Overlay(floating.current, closed)
        try:
            shown.start()
        except RuntimeError:
            self.overlay = None
            raise

    def close(self):
        if self.overlay:
            self.overlay.stop()

    def rekey(self):
        if self.overlay:
            self.overlay.rekey()

    def grab(self, box):
        """The part `box` (x, y, width, height as shares of the page) of our own window, as the screen shows it.
        The chat of a stream is YouTube's own page inside ours: its words can only be read this way."""
        import ctypes
        from ctypes import wintypes
        from PIL import ImageGrab

        window = int(self.main.native.Handle.ToInt64())
        inside, corner = wintypes.RECT(), wintypes.POINT(0, 0)
        user = ctypes.windll.user32
        if not (user.GetClientRect(wintypes.HWND(window), ctypes.byref(inside))
                and user.ClientToScreen(wintypes.HWND(window), ctypes.byref(corner))):
            raise RuntimeError("擷取畫面失敗，請再試一次。")
        x, y, w, h = (max(0.0, min(1.0, v)) for v in box)
        left, top = corner.x + round(x * inside.right), corner.y + round(y * inside.bottom)
        right = left + round(min(w, 1 - x) * inside.right)
        bottom = top + round(min(h, 1 - y) * inside.bottom)
        if right - left < 8 or bottom - top < 8:
            raise RuntimeError("框得太小了，請框大一點。")
        return ImageGrab.grab((left, top, right, bottom), all_screens=True)


class Outings:
    """The main window has no back button, so it never leaves the app. Signing in to YouTube (asked for by the
    stream's chat) gets a window of its own, and closing that one is the way back; other pages open in the browser."""

    def __init__(self, main, home):
        self.main, self.home, self.window, self.hooked = main, home, None, False
        main.events.loaded += self.hook
        main.events.closed += self.close

    def hook(self):
        if not self.hooked:
            self.hooked = True
            self.main.native.webview.NavigationStarting += self.leaving  # the only moment it can still be stopped

    def leaving(self, _sender, args):
        address = str(args.Uri)
        if address.startswith(("http://", "https://")) and not address.startswith(self.home):
            args.Cancel = True
            threading.Thread(target=self.go, args=(address,), daemon=True).start()  # not from inside the window's event

    def go(self, address):
        try:
            where = urlsplit(address)
            if where.hostname == "accounts.google.com" or where.path.startswith("/signin"):
                self.sign_in(address)
            else:
                webbrowser.open(address)
        except Exception:  # noqa: BLE001
            traceback.print_exc()

    def sign_in(self, address):
        import webview

        if self.window:
            self.window.restore()
            return
        window = self.window = webview.create_window("Login", address, width=520, height=720)

        def arrived():
            where = urlsplit(window.get_current_url() or "")
            if (where.hostname or "").endswith("youtube.com") and not where.path.startswith("/signin"):
                window.destroy()  # signed in and sent back to YouTube: done here

        def closed():
            self.window = None
            try:
                self.main.evaluate_js("window.chatSignedIn && window.chatSignedIn()")
            except Exception:  # noqa: BLE001  the main window is already going away
                traceback.print_exc()

        window.events.loaded += arrived
        window.events.closed += closed

    def close(self):
        if self.window:
            self.window.destroy()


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
    def translator():
        import storage
        return storage.model_elsewhere(P.MODEL_SMALL) or "no translation model on this computer yet"

    check("translator", translator)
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


def has_webview2():
    """Is the part of Windows that shows our page there? Older Windows 10 installations may lack it."""
    import winreg
    key = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for hive, base in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node"), (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE"),
                       (winreg.HKEY_CURRENT_USER, "Software")):
        try:
            with winreg.OpenKey(hive, base + "\\" + key) as found:
                if winreg.QueryValueEx(found, "pv")[0] not in ("", "0.0.0.0"):
                    return True
        except OSError:
            pass
    return False


def in_browser(url):
    """Without it our window would show a broken page: use the browser, and keep serving until told to stop."""
    import ctypes
    webbrowser.open(url)
    ctypes.windll.user32.MessageBoxW(0, "這台電腦缺少 Microsoft Edge WebView2，已改用瀏覽器開啟。\n用完後按「確定」結束程式。\n\n"
                                     "Microsoft Edge WebView2 is missing, so the app opened in your browser.\nPress OK when you are done.", TITLE, 0x40)


def main():
    prepare()
    try:
        if "--selftest" in sys.argv:
            code = selftest()
            sys.stdout.flush()
            os._exit(code)
        start_ollama()
        url = start_server()
        if not has_webview2():
            in_browser(url)
            stop_all()
        import webview

        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        main_window = webview.create_window(TITLE, url, width=1400, height=860, min_size=(900, 600),
                                            background_color="#000000", text_select=True)
        Outings(main_window, url)
        if "app" in sys.modules:  # we serve the page ourselves (not a copy that was already running)
            import floating

            floating.host = FloatingWindow(main_window, url)
        # not private: display preferences and playback positions survive restarts
        webview.start(private_mode=False, storage_path=str(paths.HOME / "data" / "webview"))
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, f"啟動失敗，詳細內容在： / Could not start. Details in:\n{LOG}\n\n{traceback.format_exc()[-600:]}", TITLE, 0x10)
        os._exit(1)
    stop_all()


def stop_all():
    if "live" in sys.modules:
        sys.modules["live"].shutdown()
    if "storage" in sys.modules:
        sys.modules["storage"].stop_own()
    os._exit(0)  # stop the worker thread together with the window


if __name__ == "__main__":
    main()
