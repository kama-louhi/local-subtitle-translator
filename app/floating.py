"""Floating subtitles, always on top, showing only the current line (the window itself is in overlay.py).

The page that plays the video sends the line here; the floating window asks for it. Opening the window is
the desktop program's job (host); in a plain browser the page makes its own floating window instead."""
import json

from fastapi import APIRouter, Form, HTTPException

router = APIRouter(prefix="/api/float")
host = None  # set by desktop.py: open() / close() / rekey()
_state = {"open": False, "line": {}, "commands": []}


def closed():
    """The window is gone (closed by any means)."""
    _state.update(open=False, line={}, commands=[])


def current():
    return _state["line"]


def ask(name):
    """Something pressed on the floating subtitles, for the page that plays the video."""
    if name == "toggle":
        _state["commands"].append(name)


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
    commands, _state["commands"] = _state["commands"], []
    return {"open": _state["open"], "commands": commands}
