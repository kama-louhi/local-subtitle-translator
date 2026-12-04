"""Small JSON settings file (API key, engine choice). Lives in data/settings.json, never sent anywhere but Google."""
import json
import threading
import paths

PATH = paths.HOME / "data" / "settings.json"
_lock = threading.Lock()
DEFAULTS = {"engine": "auto", "ocr_engine": "local", "gemini_key": "", "gemini_model": "",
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
    cur = load()
    cur.update({k: v for k, v in kw.items() if v is not None})
    PATH.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        PATH.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
    return cur


def use_gemini():
    s = load()
    return s["engine"] != "local" and bool(s["gemini_key"])


def public():
    s = load()
    k = s["gemini_key"]
    return {"engine": s["engine"], "ocr_engine": s["ocr_engine"], "has_key": bool(k), "key_hint": (k[:4] + "…" + k[-4:]) if len(k) > 10 else "",
            "gemini_model": s["gemini_model"], "model_dir": s["model_dir"]}
