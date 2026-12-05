"""Floating subtitles, always on top, showing only the current line (the window itself is in overlay.py).

The page that plays the video sends the line here; the floating window asks for it. Opening the window is
the desktop program's job (host); in a plain browser the page makes its own floating window instead."""
import json

from fastapi import APIRouter, Form, HTTPException

router = APIRouter(prefix="/api/float")
host = None  # set by desktop.py: open() / close() / rekey(), open_video() / close_video()
_state = {"open": False, "line": {}, "video": False}


def closed():
    """The window is gone (closed by any means)."""
    _state.update(open=False, line={})


def video_closed():
    _state["video"] = False


def current():
    return _state["line"]


def _need_host():
    if not host:
        raise HTTPException(400, "懸浮字幕視窗只有桌面程式可以開。")
    return host


@router.get("")
def info():
    return {"native": bool(host), "open": _state["open"]}


@router.post("/open")
def open_window():
    if not _state["open"]:
        try:
            _need_host().open()
        except RuntimeError as e:
            raise HTTPException(500, str(e))
        _state["open"] = True
    return {"ok": True}


@router.post("/close")
def close_window():
    if _state["open"]:
        _need_host().close()
    closed()
    return {"ok": True}


# The picture in a small window of its own (static/pip.html); the page sends it there itself.
@router.get("/video")
def video_info():
    return {"open": _state["video"]}


@router.post("/video/open")
def open_video(width: int = Form(480), height: int = Form(270)):
    _need_host().open_video(max(260, min(width, 1600)), max(100, min(height, 1600)))
    _state["video"] = True
    return {"ok": True}


@router.post("/video/close")
def close_video():
    if host:
        host.close_video()
    video_closed()
    return {"ok": True}


@router.get("/line")
def line():
    return _state["line"]


@router.post("/line")
def send_line(html: str = Form(""), zh: str = Form(""), roma: str = Form(""), show: str = Form(""),
              playing: str = Form(""), tokens: str = Form("[]"), lang: str = Form("zh")):
    try:
        parts = [{"o": str(t.get("o", "")), "r": str(t.get("r", ""))} for t in json.loads(tokens[:40000])][:600]
    except (ValueError, AttributeError, TypeError):
        parts = []
    _state["line"] = {"html": html[:20000], "zh": zh[:5000], "roma": roma == "1", "show": show == "1",
                      "playing": playing == "1", "tokens": parts, "lang": "en" if lang == "en" else "zh"}
    return {"open": _state["open"]}
