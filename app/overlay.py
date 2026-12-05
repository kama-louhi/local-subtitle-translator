"""Floating subtitles on top of everything. It opens as a frame: drag the middle to move it, drag the border to
resize. A shortcut turns it see-through, like a voice overlay: only the words are visible and the mouse passes
straight through.

A native layered window drawn with Pillow: a web view cannot be made see-through reliably.
"""
import ctypes
import json
import re
import threading
import traceback
from ctypes import wintypes as W

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import paths
import settings

SAVE = paths.HOME / "data" / "overlay.json"
HOTKEYS = {1: "adjust", 2: "zh", 3: "close"}  # the shortcuts themselves are in the settings
WIDTH = 720                                   # of the window; the text grows with it
NARROWEST, WIDEST = 360, 1600
TEXT = {"zh": {"empty": "字幕會顯示在這裡", "zh": "譯"}, "en": {"empty": "Subtitles appear here", "zh": "Tr"}}
FONTS = ("NotoSansJP-VF.ttf", "YuGothB.ttc", "meiryob.ttc", "msgothic.ttc")
FONTS_ZH = ("NotoSansTC-VF.ttf", "msjhbd.ttc", "msjh.ttc", "meiryob.ttc")
UI = ("NotoSansTC-VF.ttf", "msjh.ttc", "meiryo.ttc")
SHARP = 3  # shapes are drawn this much larger and scaled down, so that their edges are smooth

_fonts = {}


def _font(names, size, weight=b"Bold"):
    key = (names, size, weight)
    if key not in _fonts:
        for name in names:
            try:
                _fonts[key] = ImageFont.truetype(name, size)
                if name.endswith("-VF.ttf"):  # one file holding every weight
                    _fonts[key].set_variation_by_name(weight)
                break
            except OSError:
                continue
        else:
            _fonts[key] = ImageFont.load_default(size)
    return _fonts[key]


# ---------------------------------------------------------------- drawing
def _pieces(tokens):
    """[(text, reading)] cut so that lines can wrap: words stay whole, Japanese and Chinese break anywhere."""
    for text, reading in tokens:
        if reading:
            yield text, reading
        else:
            for part in re.findall(r"[A-Za-z0-9'’\-]+[.,!?:;]*\s*|.", text, re.S):
                yield part, ""


def _wrap(tokens, font, small, limit):
    """-> [[(text, reading, width)]]"""
    lines, line, used = [], [], 0
    for text, reading in _pieces(tokens):
        if text == "\n":
            lines.append(line)
            line, used = [], 0
            continue
        width = max(font.getlength(text), small.getlength(reading) + 2 if reading else 0)
        if line and used + width > limit:
            lines.append(line)
            line, used = [], 0
        line.append((text, reading, width))
        used += width
    if line:
        lines.append(line)
    return lines


BUTTONS = ("play", "zh", "close")
SIDE, GAP = 26, 2             # of the round buttons that appear while the mouse is on the frame


def _icon(name, label, on, over):
    """One round button, drawn on a 34 pixel grid."""
    side = 34 * SHARP
    icon = Image.new("RGBA", (side, side))
    pen = ImageDraw.Draw(icon)
    lit = name == "zh" and on
    if lit or over:
        pen.ellipse((0, 0, side - 1, side - 1), fill=(255, 255, 255, 255) if lit else
                    (224, 67, 90, 255) if name == "close" else (255, 255, 255, 42))
    ink = (24, 22, 32, 255) if lit else (255, 255, 255, 240)

    def at(*points):
        return [v * SHARP for v in points]

    if name == "play":
        pen.polygon(at(7, 10, 18, 17, 7, 24), fill=ink)
        pen.rectangle(at(20, 10, 23, 24), fill=ink)
        pen.rectangle(at(26, 10, 29, 24), fill=ink)
    elif name == "close":
        pen.line(at(11, 11, 23, 23), fill=ink, width=3 * SHARP)
        pen.line(at(23, 11, 11, 23), fill=ink, width=3 * SHARP)
    else:
        pen.text((side / 2, side / 2), label, font=_font(UI, 19 * SHARP), fill=ink, anchor="mm")
    return icon.resize((SIDE, SIDE), Image.LANCZOS)


def _window(width, height):
    """The dark purple of the program, as a window with slightly rounded corners."""
    across = np.add.outer(np.linspace(0, 0.3, height), np.linspace(0, 0.7, width))
    stops, colours = (0.0, 0.55, 1.0), ((42, 34, 54), (23, 20, 31), (16, 14, 22))
    shades = np.stack([np.interp(across, stops, [c[i] for c in colours]) for i in range(3)], axis=-1)
    image = Image.fromarray(shades.astype(np.uint8), "RGB").convert("RGBA")
    mask = Image.new("L", (width * SHARP, height * SHARP))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width * SHARP - 1, height * SHARP - 1), 9 * SHARP, fill=250)
    image.putalpha(mask.resize((width, height), Image.LANCZOS))
    return image


def _bar(image, label, shown, over):
    """The buttons, in a pill at the right edge -> {button name: box}; painted only if image is given a label."""
    wide, high = len(BUTTONS) * (SIDE + GAP) - GAP + 8, SIDE + 8
    left, top = image.width - 8 - wide, (image.height - high) // 2
    if label:
        pill = Image.new("RGBA", (wide * SHARP, high * SHARP))
        ImageDraw.Draw(pill).rounded_rectangle((0, 0, wide * SHARP - 1, high * SHARP - 1), high * SHARP // 2,
                                               fill=(24, 21, 33, 244), outline=(255, 255, 255, 32), width=SHARP)
        image.alpha_composite(pill.resize((wide, high), Image.LANCZOS), (left, top))
    boxes, x = {}, left + 4
    for name in BUTTONS:
        if label:
            image.alpha_composite(_icon(name, label, shown, name == over), (x, top + 4))
        boxes[name] = (x, top + 4, x + SIDE, top + 4 + SIDE)
        x += SIDE + GAP
    return boxes


def text_size(frame):
    return max(15, min(54, round(frame * 0.034)))


def draw(line, frame, show_zh, adjusting, lang="zh", hover=False, over=None):
    """-> (RGBA picture, {button name: box}). frame is the width chosen by the user. As a window the picture is that
    wide and hugs the text; see-through it is only the words, and an empty subtitle gives one transparent pixel.
    hover: the mouse is on the window, so its buttons show; over: the button under it."""
    size = text_size(frame)
    words = TEXT["en" if lang == "en" else "zh"]
    tokens = [(t.get("o", ""), t.get("r", "")) for t in line.get("tokens") or []]
    zh = line.get("zh", "") if show_zh else ""
    if adjusting and not tokens:
        tokens = [(words["empty"], "")]
    main, small = _font(FONTS, size), _font(FONTS, max(10, size * 44 // 100))
    under = _font(FONTS_ZH, max(12, size * 75 // 100))
    soft = max(3, size // 6)       # how far the shadow spreads
    pad = soft * 2 + 4
    limit = frame - pad * 2 - 8
    rows = []  # (pieces, font, colour, line height, ruby height, letter height)
    for pieces in _wrap(tokens, main, small, limit):
        ruby = int(small.size * 1.1) if any(r for _, r, _ in pieces) else 0
        rows.append((pieces, main, (255, 255, 255, 255), int(size * 1.38) + ruby, ruby, size))
    if zh:
        for pieces in _wrap([(zh, "")], under, small, limit):
            rows.append((pieces, under, (255, 233, 168, 255), int(under.size * 1.45), 0, under.size))
    if not rows:
        return Image.new("RGBA", (1, 1)), {}

    widths = [sum(w for _, _, w in r[0]) for r in rows]
    text_height = sum(r[3] for r in rows)
    if adjusting:
        width = max(frame, int(max(widths)) + 16)
        height = max(46, text_height + 12)
        top = (height - text_height) // 2
        edge = 0
    else:
        width = int(max(widths) + pad * 2)
        height = text_height + soft * 4
        top = soft * 2
        edge = max(1, size // 22)

    letters = Image.new("RGBA", (width, height))
    pen = ImageDraw.Draw(letters)
    y = top
    for (pieces, font, colour, row, ruby, letters_high), w in zip(rows, widths):
        x = (width - w) / 2
        baseline = y + ruby + int(letters_high * 1.07)
        for text, reading, step in pieces:
            pen.text((x + step / 2, baseline), text, font=font, fill=colour, anchor="ms", stroke_width=edge, stroke_fill=(10, 8, 16, 210))
            if reading:
                pen.text((x + step / 2, y + ruby), reading, font=small, fill=colour[:3] + (225,), anchor="ms",
                         stroke_width=min(edge, 1), stroke_fill=(10, 8, 16, 210))
            x += step
        y += row

    if adjusting:
        image = _window(width, height)
        image.alpha_composite(letters)
        return image, _bar(image, words["zh"] if hover else "", bool(zh), over)
    # see-through: only the words, each resting on its own soft shadow, readable on any picture without a box
    glow = letters.getchannel("A").filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(soft))
    image = Image.new("RGBA", (width, height))
    image.putalpha(glow.point(lambda a: min(180, int(a * 1.45))))
    image.alpha_composite(letters)
    return image, {}


# ---------------------------------------------------------------- the window
user32, gdi32, kernel32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("gdi32"), ctypes.WinDLL("kernel32")
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", W.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", W.HINSTANCE), ("hIcon", W.HANDLE), ("hCursor", W.HANDLE), ("hbrBackground", W.HANDLE),
                ("lpszMenuName", W.LPCWSTR), ("lpszClassName", W.LPCWSTR)]


class BLEND(ctypes.Structure):
    _fields_ = [("op", ctypes.c_byte), ("flags", ctypes.c_byte), ("alpha", ctypes.c_ubyte), ("format", ctypes.c_byte)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("size", W.DWORD), ("width", W.LONG), ("height", W.LONG), ("planes", W.WORD), ("bits", W.WORD),
                ("compression", W.DWORD), ("image", W.DWORD), ("xppm", W.LONG), ("yppm", W.LONG), ("used", W.DWORD),
                ("important", W.DWORD), ("colours", W.DWORD * 3)]


def _api(lib, name, result, *args):
    f = getattr(lib, name)
    f.restype, f.argtypes = result, list(args)
    return f


DefWindowProc = _api(user32, "DefWindowProcW", LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
RegisterClass = _api(user32, "RegisterClassW", W.ATOM, ctypes.POINTER(WNDCLASS))
CreateWindow = _api(user32, "CreateWindowExW", W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int, ctypes.c_int,
                    ctypes.c_int, ctypes.c_int, W.HWND, W.HANDLE, W.HINSTANCE, W.LPVOID)
DestroyWindow = _api(user32, "DestroyWindow", W.BOOL, W.HWND)
ShowWindow = _api(user32, "ShowWindow", W.BOOL, W.HWND, ctypes.c_int)
GetMessage = _api(user32, "GetMessageW", W.BOOL, ctypes.POINTER(W.MSG), W.HWND, W.UINT, W.UINT)
TranslateMessage = _api(user32, "TranslateMessage", W.BOOL, ctypes.POINTER(W.MSG))
DispatchMessage = _api(user32, "DispatchMessageW", LRESULT, ctypes.POINTER(W.MSG))
PostMessage = _api(user32, "PostMessageW", W.BOOL, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
PostQuit = _api(user32, "PostQuitMessage", None, ctypes.c_int)
SetTimer = _api(user32, "SetTimer", ctypes.c_size_t, W.HWND, ctypes.c_size_t, W.UINT, W.LPVOID)
GetStyle = _api(user32, "GetWindowLongPtrW", ctypes.c_ssize_t, W.HWND, ctypes.c_int)
SetStyle = _api(user32, "SetWindowLongPtrW", ctypes.c_ssize_t, W.HWND, ctypes.c_int, ctypes.c_ssize_t)
SetWindowPos = _api(user32, "SetWindowPos", W.BOOL, W.HWND, W.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.UINT)
GetWindowRect = _api(user32, "GetWindowRect", W.BOOL, W.HWND, ctypes.POINTER(W.RECT))
ScreenToClient = _api(user32, "ScreenToClient", W.BOOL, W.HWND, ctypes.POINTER(W.POINT))
Metric = _api(user32, "GetSystemMetrics", ctypes.c_int, ctypes.c_int)
LoadCursor = _api(user32, "LoadCursorW", W.HANDLE, W.HINSTANCE, W.LPVOID)
RegisterHotKey = _api(user32, "RegisterHotKey", W.BOOL, W.HWND, ctypes.c_int, W.UINT, W.UINT)
UnregisterHotKey = _api(user32, "UnregisterHotKey", W.BOOL, W.HWND, ctypes.c_int)
GetDC = _api(user32, "GetDC", W.HDC, W.HWND)
ReleaseDC = _api(user32, "ReleaseDC", ctypes.c_int, W.HWND, W.HDC)
UpdateLayered = _api(user32, "UpdateLayeredWindow", W.BOOL, W.HWND, W.HDC, ctypes.POINTER(W.POINT), ctypes.POINTER(W.SIZE),
                     W.HDC, ctypes.POINTER(W.POINT), W.COLORREF, ctypes.POINTER(BLEND), W.DWORD)
CreateDC = _api(gdi32, "CreateCompatibleDC", W.HDC, W.HDC)
CreateDIB = _api(gdi32, "CreateDIBSection", W.HBITMAP, W.HDC, ctypes.POINTER(BITMAPINFO), W.UINT,
                 ctypes.POINTER(ctypes.c_void_p), W.HANDLE, W.DWORD)
Select = _api(gdi32, "SelectObject", W.HGDIOBJ, W.HDC, W.HGDIOBJ)
DeleteObject = _api(gdi32, "DeleteObject", W.BOOL, W.HGDIOBJ)
DeleteDC = _api(gdi32, "DeleteDC", W.BOOL, W.HDC)
ModuleHandle = _api(kernel32, "GetModuleHandleW", W.HMODULE, W.LPCWSTR)
CursorPos = _api(user32, "GetCursorPos", W.BOOL, ctypes.POINTER(W.POINT))
SetCursor = _api(user32, "SetCursor", W.HANDLE, W.HANDLE)
SetCapture = _api(user32, "SetCapture", W.HWND, W.HWND)
ReleaseCapture = _api(user32, "ReleaseCapture", W.BOOL)

EX_BASE = 0x00080000 | 0x00000008 | 0x00000080 | 0x08000000  # layered, topmost, no taskbar button, never takes focus
EX_THROUGH = 0x00000020                                       # the mouse passes through
WM_DESTROY, WM_CLOSE, WM_SETCURSOR, WM_TIMER, WM_HOTKEY = 0x0002, 0x0010, 0x0020, 0x0113, 0x0312
WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP, WM_RBUTTONUP, WM_MOUSEWHEEL, WM_CAPTURECHANGED = 0x0200, 0x0201, 0x0202, 0x0205, 0x020A, 0x0215
WM_APP_ADJUST, WM_APP_KEYS = 0x8001, 0x8002
# mouse shapes: a hand over buttons, arrows along the border, the "move" cross elsewhere
CURSORS = {"button": 32649, "move": 32646, "l": 32644, "r": 32644, "t": 32645, "b": 32645,
           "tl": 32642, "br": 32642, "tr": 32643, "bl": 32643}


def zone(x, y, width, height):
    """Which part of the frame a point is on: a corner or side ("tl", "r", ...) or "move"."""
    big, edge = 14, 7  # a one-line window is low: the corners must leave room for the sides
    corner = x < big or x >= width - big, y < big or y >= height - big
    side = ("t" if y < (big if corner[0] else edge) else "b" if y >= height - (big if corner[0] else edge) else "") + \
           ("l" if x < (big if corner[1] else edge) else "r" if x >= width - (big if corner[1] else edge) else "")
    return side or "move"

_procedure = None  # the window class is registered once and keeps calling whichever overlay is open
_current = None


def _dispatch(hwnd, message, wparam, lparam):
    if _current is not None:
        try:
            result = _current.handle(hwnd, message, wparam, lparam)
            if result is not None:
                return result
        except Exception:  # noqa: BLE001  an error must not unwind through Windows
            traceback.print_exc()
    return DefWindowProc(hwnd, message, wparam, lparam)


class Overlay:
    def __init__(self, read_line, command, closed):
        """read_line() -> {tokens, zh, show, lang}; command(name) sends play/pause back; closed() after it is gone."""
        self.read_line, self.command, self.closed = read_line, command, closed
        try:
            saved = json.loads(SAVE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        self.width = max(NARROWEST, min(WIDEST, int(saved.get("width") or WIDTH)))
        self.x, self.y = saved.get("x"), saved.get("y")  # centre and bottom edge: text grows upward
        self.zh = saved.get("zh")                        # None = follow the main window
        self.adjusting = True                            # opens as a frame; the shortcut makes it see-through
        self.hwnd, self.boxes, self.drawn = None, {}, None
        self.drag, self.pressed, self.top_at = None, None, None
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    # ------------------------------------------------------------ from other threads
    def start(self):
        self.thread.start()
        if not self.ready.wait(10) or not self.hwnd:
            raise RuntimeError("懸浮字幕視窗開不起來。")

    def stop(self):
        if self.hwnd:
            PostMessage(self.hwnd, WM_CLOSE, 0, 0)

    def rekey(self):
        """The shortcuts in the settings changed."""
        if self.hwnd:
            PostMessage(self.hwnd, WM_APP_KEYS, 0, 0)

    # ------------------------------------------------------------ the window's own thread
    def _run(self):
        global _procedure, _current
        try:
            try:
                user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
            except AttributeError:
                pass
            instance = ModuleHandle(None)
            if _procedure is None:
                _procedure = WNDPROC(_dispatch)
                cls = WNDCLASS(lpfnWndProc=_procedure, hInstance=instance, lpszClassName="YTTOverlay",
                               hCursor=LoadCursor(None, ctypes.c_void_p(32512)))  # the plain arrow
                if not RegisterClass(ctypes.byref(cls)):
                    _procedure = None
                    raise ctypes.WinError(ctypes.get_last_error())
            _current = self
            self.hwnd = CreateWindow(EX_BASE, "YTTOverlay", "字幕", 0x80000000, 0, 0, 1, 1, None, None, instance, None)
            if not self.hwnd:
                raise ctypes.WinError(ctypes.get_last_error())
            self._register()
            self._apply_style()
            self._render()
            ShowWindow(self.hwnd, 8)  # shown without taking the focus
            SetTimer(self.hwnd, 1, 150, None)
            self.ready.set()
            message = W.MSG()
            while GetMessage(ctypes.byref(message), None, 0, 0) > 0:
                TranslateMessage(ctypes.byref(message))
                DispatchMessage(ctypes.byref(message))
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            self.hwnd = None
        finally:
            self.ready.set()
            self.closed()

    def _register(self):
        chosen = settings.keys()
        for number, name in HOTKEYS.items():
            UnregisterHotKey(self.hwnd, number)
            mods, code = settings.parse_key(chosen[name])
            if not RegisterHotKey(self.hwnd, number, mods | 0x4000, code):
                print(f"[overlay] shortcut {chosen[name]} is taken by another program")

    def _apply_style(self):
        SetStyle(self.hwnd, -20, EX_BASE if self.adjusting else EX_BASE | EX_THROUGH)
        SetWindowPos(self.hwnd, W.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010 | 0x0020)

    def _save(self):
        try:
            SAVE.parent.mkdir(parents=True, exist_ok=True)
            SAVE.write_text(json.dumps({"width": self.width, "x": self.x, "y": self.y, "zh": self.zh}), encoding="utf-8")
        except OSError:
            traceback.print_exc()

    def _screen(self):
        """The whole desktop (all monitors) and the main screen."""
        return (Metric(76), Metric(77), Metric(78), Metric(79)), (Metric(0), Metric(1))

    def _render(self, force=False):
        line = self.read_line() or {}
        show = self.zh if self.zh is not None else bool(line.get("show"))
        hover, over = False, None
        if self.adjusting and self.hwnd:
            mouse, box = W.POINT(), W.RECT()
            CursorPos(ctypes.byref(mouse))
            GetWindowRect(self.hwnd, ctypes.byref(box))
            hover = bool(self.drag or self.pressed) or (box.left <= mouse.x < box.right and box.top <= mouse.y < box.bottom)
            over = self._button_at(mouse.x - box.left, mouse.y - box.top) if hover and not self.drag else None
        key = json.dumps([line.get("tokens"), line.get("zh"), show, self.adjusting, self.width, line.get("lang"), hover, over])
        if key == self.drawn and not force:
            return
        self.drawn = key
        (left, top, wide, tall), (screen_w, screen_h) = self._screen()
        image, self.boxes = draw(line, min(self.width, int(screen_w * 0.95)), show, self.adjusting, line.get("lang", "zh"), hover, over)
        width, height = image.size
        if self.x is None:
            self.x, self.y = screen_w // 2, int(screen_h * 0.86)
        if self.top_at is not None:  # being resized from below: the top edge stays where it was
            self.y = self.top_at + height
        x = max(left, min(left + wide - width, int(self.x - width / 2)))
        y = max(top, min(top + tall - height, int(self.y - height)))
        self._show(image, (x, y))

    def _show(self, image, position):
        width, height = image.size
        pixels = np.array(image, dtype=np.uint16)
        pixels[..., :3] = pixels[..., :3] * pixels[..., 3:] // 255  # Windows wants colours already scaled by alpha
        data = pixels[..., [2, 1, 0, 3]].astype(np.uint8).tobytes()
        screen = GetDC(None)
        memory = CreateDC(screen)
        info = BITMAPINFO(size=40, width=width, height=-height, planes=1, bits=32)
        bits = ctypes.c_void_p()
        bitmap = CreateDIB(screen, ctypes.byref(info), 0, ctypes.byref(bits), None, 0)
        try:
            ctypes.memmove(bits, data, len(data))
            old = Select(memory, bitmap)
            where = ctypes.byref(W.POINT(*position)) if position else None
            UpdateLayered(self.hwnd, screen, where, ctypes.byref(W.SIZE(width, height)), memory, ctypes.byref(W.POINT(0, 0)),
                          0, ctypes.byref(BLEND(0, 0, 255, 1)), 2)
            Select(memory, old)
        finally:
            DeleteObject(bitmap)
            DeleteDC(memory)
            ReleaseDC(None, screen)

    def _button_at(self, x, y):
        return next((name for name, (a, b, c, d) in self.boxes.items() if a <= x <= c and b <= y <= d), None)

    def _under_mouse(self, pressed_at=None):
        """(button or None, zone, mouse position on the screen, window box). pressed_at is the point a click message
        carries: by the time it is handled, a quick hand has already moved on."""
        mouse, box = W.POINT(), W.RECT()
        GetWindowRect(self.hwnd, ctypes.byref(box))
        if pressed_at is None:
            CursorPos(ctypes.byref(mouse))
        else:
            mouse.x = box.left + ctypes.c_short(pressed_at & 0xFFFF).value
            mouse.y = box.top + ctypes.c_short((pressed_at >> 16) & 0xFFFF).value
        x, y = mouse.x - box.left, mouse.y - box.top
        return self._button_at(x, y), zone(x, y, box.right - box.left, box.bottom - box.top), (mouse.x, mouse.y), box

    def _press(self, name):
        if name == "play":
            self.command("toggle")
        elif name == "zh":
            line = self.read_line() or {}
            self.zh = not (self.zh if self.zh is not None else bool(line.get("show")))
        elif name == "close":
            DestroyWindow(self.hwnd)
            return
        self._save()
        self._render(force=True)

    def _resize(self, width):
        (_, _, _, _), (screen_w, _) = self._screen()
        self.width = max(NARROWEST, min(WIDEST, int(screen_w * 0.95), int(width)))

    def _grab(self, point):
        button, part, mouse, box = self._under_mouse(point)
        if button:
            self.pressed = button
        else:
            self.drag = (part, mouse, (box.left, box.top, box.right, box.bottom), self.width)
        SetCapture(self.hwnd)

    def _dragged(self):
        part, (mx, my), (left, top, right, bottom), width = self.drag
        mouse = W.POINT()
        CursorPos(ctypes.byref(mouse))
        dx, dy = mouse.x - mx, mouse.y - my
        if part == "move":
            self.x, self.y = (left + right) // 2 + dx, bottom + dy
            SetWindowPos(self.hwnd, None, left + dx, top + dy, 0, 0, 0x0001 | 0x0004 | 0x0010)
            return
        if "l" in part or "r" in part:
            self._resize(width + (dx if "r" in part else -dx))
            if "r" in part:
                self.x = left + self.width // 2   # the other side stays put
            else:
                self.x = right - self.width // 2
        else:
            tall = bottom - top
            self._resize(width * (tall + (dy if part == "b" else -dy)) / tall)
        self.top_at = top if "b" in part else None
        if "b" not in part:
            self.y = bottom
        self._render(force=True)

    def _release(self, point):
        pressed, self.pressed = self.pressed, None
        drag, self.drag, self.top_at = self.drag, None, None
        ReleaseCapture()
        if pressed and self._under_mouse(point)[0] == pressed:
            self._press(pressed)
        elif drag:
            box = W.RECT()
            GetWindowRect(self.hwnd, ctypes.byref(box))
            self.x, self.y = (box.left + box.right) // 2, box.bottom
            self._save()

    def handle(self, hwnd, message, wparam, lparam):
        if message == WM_TIMER:
            self._render()
        elif message == WM_SETCURSOR and self.adjusting:
            button, part, _, _ = self._under_mouse()
            if self.drag:
                button, part = None, self.drag[0]
            SetCursor(LoadCursor(None, ctypes.c_void_p(CURSORS["button" if button else part])))
            return 1
        elif message == WM_LBUTTONDOWN and self.adjusting:
            self._grab(lparam)
        elif message == WM_MOUSEMOVE:
            if self.drag:
                self._dragged()
            else:
                self._render()
        elif message == WM_LBUTTONUP and (self.drag or self.pressed):
            self._release(lparam)
        elif message == WM_CAPTURECHANGED:
            self.drag = self.pressed = self.top_at = None
        elif message == WM_RBUTTONUP:
            self._press("zh")
        elif message == WM_MOUSEWHEEL:
            self._resize(self.width + (66 if ctypes.c_short((wparam >> 16) & 0xFFFF).value > 0 else -66))
            self._save()
            self._render(force=True)
        elif message == WM_APP_KEYS:
            self._register()
        elif message == WM_HOTKEY and wparam == 2:
            self._press("zh")
        elif message == WM_HOTKEY and wparam == 3:
            DestroyWindow(hwnd)
        elif message in (WM_HOTKEY, WM_APP_ADJUST):
            self.adjusting = not self.adjusting
            self.drag = self.pressed = self.top_at = None
            self._apply_style()
            self._save()
            self._render(force=True)
        elif message == WM_CLOSE:
            DestroyWindow(hwnd)
        elif message == WM_DESTROY:
            for number in HOTKEYS:
                UnregisterHotKey(hwnd, number)
            self._save()
            self.hwnd = None
            PostQuit(0)
        else:
            return None
        return 0
