"""Small JSON settings file (API key, engine choice). Lives in data/settings.json, never sent anywhere but Google."""
import json
import os
import threading
import paths

PATH = paths.HOME / "data" / "settings.json"
_lock = threading.RLock()
# shortcuts, written as the browser names keys. The first three work everywhere (they steer the floating subtitles).
GLOBAL_KEYS = ("adjust", "zh", "close")
DEFAULT_KEYS = {"adjust": "Ctrl+Alt+KeyS", "zh": "Ctrl+Alt+KeyT", "close": "Ctrl+Alt+KeyX", "play": "Space",
                "back": "ArrowLeft", "forward": "ArrowRight", "speed": "KeyS", "mute": "KeyM", "full": "KeyF"}
# key name -> Windows virtual key code
KEY_CODES = {**{f"Key{c}": ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}, **{f"Digit{n}": 0x30 + n for n in range(10)},
             **{f"Numpad{n}": 0x60 + n for n in range(10)}, **{f"F{n}": 0x6F + n for n in range(1, 25)},
             "Space": 0x20, "Enter": 0x0D, "PageUp": 0x21, "PageDown": 0x22, "End": 0x23, "Home": 0x24, "ArrowLeft": 0x25,
             "ArrowUp": 0x26, "ArrowRight": 0x27, "ArrowDown": 0x28, "Insert": 0x2D, "Delete": 0x2E, "Semicolon": 0xBA,
             "Equal": 0xBB, "Comma": 0xBC, "Minus": 0xBD, "Period": 0xBE, "Slash": 0xBF, "Backquote": 0xC0,
             "BracketLeft": 0xDB, "Backslash": 0xDC, "BracketRight": 0xDD, "Quote": 0xDE}
MODIFIERS = {"Alt": 1, "Ctrl": 2, "Shift": 4}
DEFAULTS = {"keys": {}, "engine": "auto", "ocr_engine": "local", "gemini_key": "", "gemini_model": "", "auto_local": True,
            "local_translate": False,
            "data_dir": "", "model_dir": ""}  # empty = default folders


def load():
    with _lock:
        try:
            return {**DEFAULTS, **json.loads(PATH.read_text(encoding="utf-8"))}
        except Exception:  # noqa: BLE001
            return dict(DEFAULTS)


def get(name):
    return load().get(name, DEFAULTS.get(name))


def update(**kw):
    with _lock:  # two changes at once must not undo each other
        cur = load()
        cur.update({k: v for k, v in kw.items() if v is not None})
        PATH.parent.mkdir(parents=True, exist_ok=True)
        new = PATH.with_name(PATH.name + ".tmp")  # a crash while writing must not lose the settings (API key)
        new.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(new, PATH)
    return cur


def parse_key(combo):
    """"Ctrl+Alt+KeyS" -> (modifier bits, virtual key code), or None."""
    *mods, key = str(combo).split("+")
    if key not in KEY_CODES or any(m not in MODIFIERS for m in mods):
        return None
    return sum(MODIFIERS[m] for m in set(mods)), KEY_CODES[key]


def clean_keys(chosen):
    """Only known actions and keys. A shortcut that works everywhere must not swallow ordinary typing."""
    good = {}
    for name, combo in (chosen or {}).items():
        parsed = parse_key(combo) if name in DEFAULT_KEYS else None
        if not parsed or (name in GLOBAL_KEYS and not parsed[0] & 3 and not 0x70 <= parsed[1] <= 0x87):
            continue
        if combo != DEFAULT_KEYS[name]:
            good[name] = combo
    return good


def keys():
    return {**DEFAULT_KEYS, **clean_keys(load().get("keys"))}


def use_gemini():
    s = load()
    return s["engine"] != "local" and bool(s["gemini_key"])


def public():
    s = load()
    k = s["gemini_key"]
    return {"engine": s["engine"], "ocr_engine": s["ocr_engine"], "has_key": bool(k), "key_hint": (k[:4] + "…" + k[-4:]) if len(k) > 10 else "",
            "gemini_model": s["gemini_model"], "model_dir": s["model_dir"], "auto_local": bool(s["auto_local"]),
            "local_translate": bool(s["local_translate"]),
            "keys": {**DEFAULT_KEYS, **clean_keys(s.get("keys"))}}
