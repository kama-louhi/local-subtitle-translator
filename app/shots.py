"""Text captured from the picture: crop a box out of one frame, read it (local OCR or Gemini), translate.

Stored in data/jobs/<id>/shots.json, separate from job.json so the processing worker can't overwrite it.
"""
import base64
import gc
import json
import os
import re
import subprocess
import threading
import time
import uuid

import pipeline as P
import words

lock = threading.Lock()
_ocr = None
_KANA_KANJI = re.compile(r"[぀-ヿ一-鿿]")


def load(job_id):
    try:
        return json.loads((P.job_dir(job_id) / "shots.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def save(job_id, items):
    items.sort(key=lambda s: s["t"])
    d = P.job_dir(job_id)
    tmp = d / "shots.json.tmp"
    tmp.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, d / "shots.json")


def annotate(shot):
    """Furigana / romaji for Japanese text."""
    shot.pop("words", None)
    if _KANA_KANJI.search(shot.get("text", "")):
        shot["words"] = [w for line in [shot["text"]] for w in P.readings(line)]
    return shot


def words_changed(entries):
    """Captured screen text gets the new readings too."""
    for p in P.DATA.glob("*/shots.json"):
        with lock:
            items = load(p.parent.name)
            hit = [s for s in items if any(words.written(e, s.get("text", "")) for e in entries)]
            for s in hit:
                annotate(s)
            if hit:
                save(p.parent.name, items)


def _crop(job, t, box):
    """Cut the selected box (fractions of the frame) out of the frame at time t."""
    x, y, w, h = box
    out = P.job_dir(job["id"]) / f"crop-{uuid.uuid4().hex[:6]}.png"
    vf = f"crop=iw*{w:.5f}:ih*{h:.5f}:iw*{x:.5f}:ih*{y:.5f}"
    r = subprocess.run([P.ffmpeg_exe(), "-y", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", job["media"],
                        "-frames:v", "1", "-vf", vf, str(out)], capture_output=True)
    if r.returncode != 0 or not out.exists():
        raise RuntimeError("擷取畫面失敗（這個檔案可能沒有影像，或框得太小）。")
    return out


def _engine():
    global _ocr
    if _ocr is None:
        from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
        # PP-OCRv5 server model: one model for Japanese / English / Chinese, good on outlined captions
        _ocr = RapidOCR(params={"Rec.ocr_version": OCRVersion.PPOCRV5, "Rec.lang_type": LangRec.CH,
                                "Rec.model_type": ModelType.SERVER})
    return _ocr


def ocr_local(png):
    import cv2
    import numpy as np
    img = cv2.imdecode(np.fromfile(str(png), dtype=np.uint8), cv2.IMREAD_COLOR)  # non-ASCII paths are fine
    engine = _engine()
    found = engine(img)
    if not found.txts:  # a tight box around one line: skip detection and read it directly
        found = engine(img, use_det=False, use_cls=False)
    texts = [t.strip() for t, s in zip(found.txts or (), found.scores or ()) if t.strip() and s > 0.4]
    gc.collect()
    return "\n".join(texts)


def read(job, t, box, engine):
    """-> (text, zh, note). note explains why zh is missing, if it is."""
    png = _crop(job, t, box)
    try:
        switched = ""
        if engine == "gemini":
            import gemini
            try:
                text, zh = gemini.read_image(job, png)
                return text, P.finish(text, zh, P.target_of(job)), ""
            except gemini.GeminiQuota as e:
                P.switch_to_local(None, e)
                switched = P.SWITCHED
        text = ocr_local(png)
    finally:
        png.unlink(missing_ok=True)
    if not text:
        raise RuntimeError("框起來的地方認不出文字，可以框大一點，或改用 Google Gemini。")
    try:
        zh, note = translate(job, text, "local"), ""
    except Exception as e:  # noqa: BLE001  keep the recognized text even if translation can't run now
        zh, note = "", f"文字已擷取，但翻譯沒完成：{e}"
    return text, zh, note or switched


def swap_language(job_id, old, target):
    """Keep each capture's translation per language. -> how many still need translating."""
    with lock:
        items = load(job_id)
        missing = 0
        for s in items:
            alt = s.pop("alt", {})
            if s.get("zh"):
                alt[old] = s["zh"]
            s["zh"] = alt.pop(target, "")
            missing += not s["zh"]
            if alt:
                s["alt"] = alt
        if items:
            save(job_id, items)
    return missing


def translate_missing(job, engine):
    """Called by the worker (which already holds the GPU lock)."""
    for s in load(job["id"]):
        if s.get("zh"):
            continue
        one_line = " ".join(s["text"].split())
        if engine == "gemini":
            import gemini
            zh = P.finish(one_line, gemini.redo_text(job, one_line), P.target_of(job))
        else:
            zh = P.translate_text(job, one_line)
        with lock:
            items = load(job["id"])
            for cur in items:
                if cur["id"] == s["id"] and cur["text"] == s["text"]:
                    cur["zh"] = zh
            save(job["id"], items)


def translate(job, text, engine):
    one_line = " ".join(text.split())
    res = P.redo_line(job, "translate", engine, 0, 1, one_line)
    if not res["zh"]:
        raise RuntimeError("沒有得到翻譯結果")
    return res["zh"]


def add(job, t, box, engine):
    text, zh, note = read(job, t, box, engine)
    shot = annotate({"id": uuid.uuid4().hex[:8], "t": round(t, 3), "box": [round(v, 5) for v in box],
                     "text": text, "zh": zh, "engine": engine, "created": time.time()})
    with lock:
        items = load(job["id"])
        items.append(shot)
        save(job["id"], items)
    return shot, note
