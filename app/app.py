import json
import mimetypes
import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

import floating
import gemini as G
import live as L
import pipeline as P
import settings as S
import shots as C
import storage
import words as W
import records as R

app = FastAPI()
STATIC = Path(__file__).resolve().parent / "static"


_moving = threading.Lock()
_LOCAL = {"127.0.0.1", "localhost"}


@app.middleware("http")
async def local_only(request: Request, call_next):
    """Other web pages open in the user's browser must not be able to drive this local server."""
    origin = request.headers.get("origin")
    if urlsplit("//" + request.headers.get("host", "")).hostname not in _LOCAL or (
            request.method != "GET" and origin is not None and urlsplit(origin).hostname not in _LOCAL):
        return JSONResponse({"detail": "只接受本機的操作"}, status_code=403)
    if request.method != "GET" and _moving.locked():
        return JSONResponse({"detail": "正在搬移影片資料夾，請稍候。"}, status_code=409)
    return await call_next(request)


@app.middleware("http")
async def no_cache_ui(request: Request, call_next):
    resp = await call_next(request)
    p = request.url.path
    if p == "/" or p.startswith("/static/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.on_event("startup")
def _startup():
    P.start_worker()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/jobs")
def jobs():
    return P.list_jobs()


@app.post("/api/jobs")
async def create_job(source: str = Form(""), lang: str = Form("auto"), use_subs: str = Form("1"), target: str = Form("zh"),
                     sound: str = Form("auto"), height: int = Form(1080),
                     file: UploadFile | None = File(None)):
    if not source.strip() and not file:
        raise HTTPException(400, "請輸入網址、檔案路徑，或選擇檔案")
    job_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    d = P.job_dir(job_id)
    d.mkdir(parents=True)
    title = ""
    if file and file.filename:
        ext = Path(file.filename).suffix or ".mp4"
        with open(d / f"upload{ext}", "wb") as f:
            shutil.copyfileobj(file.file, f, 1024 * 1024)
        title = Path(file.filename).stem
        source = source or file.filename
    job = {"id": job_id, "source": source, "title": title or source, "lang_pref": lang, "use_subs": use_subs != "0",
           "target": "en" if target == "en" else "zh",
           "sound": sound if sound in ("auto", "speech", "music") else "auto",
           "height": height if height in P.HEIGHTS else 1080,
           "status": "queued", "stage": "queued", "progress": 0, "message": "排隊中…",
           "created": time.time(), "segments": []}
    P.save_job(job)
    P.enqueue(job_id)
    return {"id": job_id}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = P.load_job(job_id)
    if not job:
        raise HTTPException(404)
    job = dict(job)
    job["has_media"] = bool(job.pop("media", None))
    P._queue_msg(job)
    return job


@app.post("/api/jobs/{job_id}/retry")
def retry(job_id: str):
    G.reset()
    job = P.load_job(job_id)
    if not job:
        raise HTTPException(404)
    for s in job.get("segments") or []:
        if not s.get("zh") and not s.get("edited"):
            s.pop("zh", None)  # an empty translation is one still to be made
    if job["status"] == "done":
        job["retarget"] = True  # only what is missing, from the text: nothing else is done over
    job["status"] = "queued"
    job["message"] = "排隊中…"
    P.save_job(job)
    P.enqueue(job_id)
    return {"ok": True}


def _public_settings():
    return {**S.public(), "data_dir": str(P.DATA), "default_data_dir": str(storage.DEFAULT_DATA),
            "data_warning": P.DATA_WARNING}


@app.post("/api/jobs/{job_id}/quality")
def set_quality(job_id: str, height: int = Form(...)):
    """Download the picture of a finished video again at another quality; subtitles stay as they are."""
    job = P.load_job(job_id)
    if not job:
        raise HTTPException(404)
    if height not in P.HEIGHTS:
        raise HTTPException(400, "格式錯誤")
    if job["status"] != "done":
        raise HTTPException(409, "影片處理完成後才能換畫質。")
    if not job["source"].strip().strip('"').startswith(("http://", "https://")):
        raise HTTPException(400, "只有網址新增的影片可以換畫質。")
    job.update(requality=height, status="queued", stage="queued", progress=0, message="排隊中…")
    job.pop("notice", None)
    P.save_job(job)
    P.enqueue(job_id)
    return {"ok": True}


@app.post("/api/jobs/{job_id}/target")
def set_target(job_id: str, target: str = Form(...)):
    """Translate a finished video into the other language."""
    job = P.load_job(job_id)
    if not job:
        raise HTTPException(404)
    if target not in ("zh", "en"):
        raise HTTPException(400, "格式錯誤")
    if job["status"] != "done":
        raise HTTPException(409, "影片處理完成後才能切換翻譯語言。")
    if target == "en" and job.get("lang") == "en":
        raise HTTPException(400, "原文就是英文，不需要翻成英文。")
    P.set_target(job, target)
    return {"ok": True}


@app.get("/api/settings")
def get_settings():
    return _public_settings()


@app.post("/api/pick-folder")
def pick_folder(initial: str = Form("")):
    try:
        return {"path": storage.pick_folder(initial)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, str(e))


@app.post("/api/storage")
def post_storage(data_dir: str = Form(""), model_dir: str = Form(""), move: str = Form("")):
    """Empty field = back to the default folder."""
    if not _moving.acquire(blocking=False):
        raise HTTPException(409, "正在搬移影片資料夾，請稍候。")
    try:
        models = str(storage.check_folder(model_dir)) if model_dir.strip() else ""
        target = storage.check_folder(data_dir.strip() or str(storage.DEFAULT_DATA), current=P.DATA)
        left = P.set_data_dir(target, bool(move))
        S.update(model_dir=models)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except P.Busy as e:
        raise HTTPException(409, str(e))
    finally:
        _moving.release()
    return {**_public_settings(), "left_behind": left}


@app.post("/api/settings")
def post_settings(engine: str = Form(None), gemini_key: str = Form(None), ocr_engine: str = Form(None),
                  auto_local: str = Form(None), keys: str = Form(None),
                  local_translate: str = Form(None)):
    if keys is not None:
        try:
            S.update(keys=S.clean_keys(json.loads(keys[:4000])))
        except (ValueError, AttributeError):
            raise HTTPException(400, "格式錯誤")
        if floating.host:
            floating.host.rekey()
    if auto_local in ("0", "1"):
        S.update(auto_local=auto_local == "1")
    if local_translate in ("0", "1"):
        S.update(local_translate=local_translate == "1")
        if local_translate == "1":
            L.fill()  # lines on screen without a translation get one now
    if ocr_engine in ("local", "gemini"):
        S.update(ocr_engine=ocr_engine)
    if gemini_key is not None:
        gemini_key = gemini_key.strip()
        if gemini_key:
            try:
                model = G.test_key(gemini_key)
            except G.GeminiError as e:
                raise HTTPException(400, str(e))
            except Exception as e:  # noqa: BLE001
                raise HTTPException(400, f"無法連到 Gemini：{e}")
            S.update(gemini_key=gemini_key)
            G.reset()
            return {**_public_settings(), "model": model}
        S.update(gemini_key="")
    if engine in ("auto", "local"):
        S.update(engine=engine)
        G.reset()  # saved from the settings window
    return _public_settings()


def _done_job(job_id):
    job = P.load_job(job_id)
    if not job:
        raise HTTPException(404)
    if job["status"] not in ("done", "error"):
        raise HTTPException(409, "影片還在處理中，跑完才能修改。")
    return job


def _editable_line(job_id, index, orig_start):
    job = _done_job(job_id)
    segs = job.get("segments") or []
    if not 0 <= index < len(segs) or abs(segs[index]["start"] - orig_start) > 0.05:
        raise HTTPException(409, "字幕已經變動，請重新整理頁面。")
    return job


@app.post("/api/jobs/{job_id}/line")
def edit_line(job_id: str, index: int = Form(...), orig_start: float = Form(...), start: float = Form(0),
              end: float = Form(0), text: str = Form(""), zh: str = Form(""), delete: str = Form("")):
    job = _editable_line(job_id, index, orig_start)
    if delete:
        P.delete_line(job, index)
    else:
        if not text.strip() or end <= start or start < 0:
            raise HTTPException(400, "原文不能空白，結束時間要大於開始時間。")
        P.save_line(job, index, start, end, text.strip(), zh.strip())
    return {"ok": True}


@app.post("/api/jobs/{job_id}/lines/add")
def add_line(job_id: str, start: float = Form(...), end: float = Form(...), text: str = Form(""), zh: str = Form("")):
    """A line the recognition missed, typed in by the user."""
    job = _done_job(job_id)
    if not text.strip() or end <= start or start < 0:
        raise HTTPException(400, "原文不能空白，結束時間要大於開始時間。")
    return {"index": P.insert_line(job, start, end, text.strip(), zh.strip())}


@app.post("/api/jobs/{job_id}/replace")
def replace_speech(job_id: str, text: str = Form(...), zh: str = Form(""), index: int = Form(None),
                   orig_start: float = Form(None), start: float = Form(None), end: float = Form(None)):
    """Put captured screen text into the transcript: over one clicked line, or over a time range."""
    if not text.strip():
        raise HTTPException(400, "原文不能空白。")
    if index is not None and orig_start is not None:
        job = _editable_line(job_id, index, orig_start)
        seg = job["segments"][index]
        start, end = seg["start"], seg["end"]
        P.save_line(job, index, start, end, text.strip(), zh.strip())
        return {"index": seg["id"]}
    job = P.load_job(job_id)
    if not job:
        raise HTTPException(404)
    if job["status"] not in ("done", "error"):
        raise HTTPException(409, "影片還在處理中，跑完才能修改。")
    if start is None or end is None or start < 0 or end <= start:
        raise HTTPException(400, "結束時間要大於開始時間。")
    return {"index": P.replace_lines(job, start, end, text.strip(), zh.strip())}


@app.post("/api/jobs/{job_id}/lines/delete")
def delete_lines(job_id: str, items: str = Form(...)):
    try:
        pairs = [(int(i), float(start)) for i, start in json.loads(items)]
    except (ValueError, TypeError):
        raise HTTPException(400, "格式錯誤")
    if not pairs:
        raise HTTPException(400, "沒有選任何句子")
    for index, start in pairs:  # validate everything before removing anything
        job = _editable_line(job_id, index, start)
    for index in sorted({i for i, _ in pairs}, reverse=True):
        P.delete_line(job, index)
    return {"ok": True}


@app.post("/api/jobs/{job_id}/line/redo")
def redo_line(job_id: str, index: int = Form(...), orig_start: float = Form(...), mode: str = Form(...),
              engine: str = Form(...), start: float = Form(...), end: float = Form(...), text: str = Form("")):
    job = _done_job(job_id) if index == -1 else _editable_line(job_id, index, orig_start)  # -1: a new line
    if mode == "asr" and not 0 <= start < end <= start + 60:
        raise HTTPException(400, "時間範圍要在 60 秒以內，結束要大於開始。")
    if engine == "gemini" and not S.get("gemini_key"):
        raise HTTPException(400, "還沒設定 Gemini API key。")
    try:
        return P.redo_line(job, mode, engine, start, end, text.strip())
    except P.Busy as e:
        raise HTTPException(409, str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, str(e))


def _media_job(job_id):
    job = P.load_job(job_id)
    if not job or not job.get("media"):
        raise HTTPException(404, "找不到影片")
    return job


def _check_engine(engine):
    if engine not in ("local", "gemini"):
        raise HTTPException(400, "引擎錯誤")
    if engine == "gemini" and not S.get("gemini_key"):
        raise HTTPException(400, "還沒設定 Gemini API key。")


def _run_shot(fn):
    try:
        return fn()
    except P.Busy as e:
        raise HTTPException(409, str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, str(e))


@app.get("/api/jobs/{job_id}/shots")
def list_shots(job_id: str):
    return C.load(job_id)


@app.post("/api/jobs/{job_id}/shots")
def add_shot(job_id: str, t: float = Form(...), x: float = Form(...), y: float = Form(...), w: float = Form(...),
             h: float = Form(...), engine: str = Form(...)):
    job = _media_job(job_id)
    _check_engine(engine)
    if not (t >= 0 and 0 <= x < 1 and 0 <= y < 1 and 0.005 < w <= 1.001 - x and 0.005 < h <= 1.001 - y):
        raise HTTPException(400, "框選範圍不正確，請重新框一次。")
    shot, note = _run_shot(lambda: C.add(job, t, (x, y, w, h), engine))
    return {"shot": shot, "note": note}


def _find_shot(items, shot_id):
    for s in items:
        if s["id"] == shot_id:
            return s
    raise HTTPException(404, "這筆畫面文字已經不存在")


@app.post("/api/jobs/{job_id}/shots/{shot_id}")
def edit_shot(job_id: str, shot_id: str, t: float = Form(...), text: str = Form(...), zh: str = Form("")):
    if not text.strip() or t < 0:
        raise HTTPException(400, "原文不能空白。")
    with C.lock:
        items = C.load(job_id)
        shot = _find_shot(items, shot_id)
        shot.update(t=round(t, 3), text=text.strip(), zh=zh.strip())
        C.annotate(shot)
        C.save(job_id, items)
    return shot


@app.post("/api/jobs/{job_id}/shots/{shot_id}/redo")
def redo_shot(job_id: str, shot_id: str, mode: str = Form(...), engine: str = Form(...), text: str = Form("")):
    job = _media_job(job_id)
    _check_engine(engine)
    shot = _find_shot(C.load(job_id), shot_id)
    if mode == "ocr":
        got, zh, note = _run_shot(lambda: C.read(job, shot["t"], shot["box"], engine))
        return {"text": got, "zh": zh, "note": note}
    if not text.strip():
        raise HTTPException(400, "原文不能空白。")
    return {"text": text, "zh": _run_shot(lambda: C.translate(job, text, engine)), "note": ""}


@app.delete("/api/jobs/{job_id}/shots/{shot_id}")
def delete_shot(job_id: str, shot_id: str):
    with C.lock:
        items = C.load(job_id)
        items.remove(_find_shot(items, shot_id))
        C.save(job_id, items)
    return {"ok": True}


@app.delete("/api/jobs/{job_id}")
def delete(job_id: str):
    return {"ok": True, "removed": P.delete_job(job_id)}


@app.get("/api/jobs/{job_id}/media")
def media(job_id: str, request: Request):
    job = P.load_job(job_id)
    if not job or not job.get("media"):
        raise HTTPException(404)
    path = Path(job["media"])
    size = path.stat().st_size
    ctype = mimetypes.guess_type(str(path))[0] or "video/mp4"
    rng = request.headers.get("range")
    start, end = 0, size - 1
    status = 200
    if rng and rng.startswith("bytes="):
        a, _, b = rng[6:].split(",")[0].partition("-")
        if a:
            start = int(a)
            end = int(b) if b else size - 1
        else:
            start = size - int(b)
        end = min(end, size - 1)
        status = 206

    def body():
        pos, left = start, end - start + 1
        while left > 0:
            try:
                with open(path, "rb") as f:
                    f.seek(pos)
                    chunk = f.read(min(1024 * 1024, left))
            except OSError:  # the video was deleted meanwhile
                break
            if not chunk:
                break
            pos += len(chunk)
            left -= len(chunk)
            yield chunk

    headers = {"Accept-Ranges": "bytes", "Content-Length": str(end - start + 1)}
    if status == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    return StreamingResponse(body(), status_code=status, headers=headers, media_type=ctype)


# ---------------------------------------------------------------- live streams (separate from the library)
@app.get("/api/live")
def live_status(at: float = -1, seen: str = ""):
    # at: where the viewer of an archive is. Plain values only, so sent as they are: converting hundreds of lines
    # one value at a time, several times a second, kept a processor core busy for nothing
    return JSONResponse(L.status(at if at >= 0 else None, seen))


@app.post("/api/live/start")
def live_start(url: str = Form(...), lang: str = Form("auto"), target: str = Form("zh"), engine: str = Form("")):
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(400, "請貼上直播網址。")
    try:
        L.start(url, lang if lang in ("ja", "en") else "auto", "en" if target == "en" else "zh", engine)
    except P.Busy as e:
        raise HTTPException(409, str(e))
    return {"ok": True}


@app.post("/api/live/close")
def live_close():
    L.close()
    return {"ok": True}


def _record(fn, name):
    try:
        return fn(name)
    except (KeyError, OSError):
        raise HTTPException(404, "找不到這份紀錄。")


@app.get("/api/live/records")
def live_records():
    return {"records": R.listing()}


@app.get("/api/live/record")
def live_record(name: str):
    return {"text": _record(R.read, name)}


@app.post("/api/live/records/delete")
def delete_record(name: str = Form(...)):
    _record(R.delete, name)
    return {"records": R.listing()}


@app.post("/api/live/records/folder")
def records_folder():
    R.open_folder()
    return {"ok": True}


@app.post("/api/live/engine")
def live_engine(engine: str = Form(...)):
    try:
        L.switch("gemini" if engine == "gemini" else "local")
    except RuntimeError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.get("/api/words")
def get_words():
    return {"words": W.load(), "pending": P.rewording()}


@app.post("/api/words")
def post_words(words: str = Form(...), job: str = Form("")):
    """The whole list as the page has it now. It takes effect at once, also on the subtitles that are already there.
    job: the video on screen, whose translations are brought up to date too."""
    old = W.load()
    try:
        new = W.save(json.loads(words[:200000]))
    except ValueError:
        raise HTTPException(400, "格式錯誤")
    changed = W.changed(old, new)
    if changed:
        P.words_changed(changed)
        C.words_changed(changed)
        L.reword(changed)
        meant = [x for x in changed if x in new and x["meaning"]]
        if meant and re.fullmatch(r"[A-Za-z0-9_-]+", job):
            P.reword(job, meant, L.running())
    return {"words": new, "pending": P.rewording()}


@app.get("/api/words/reading")
def word_reading(text: str = ""):
    """A first guess of how a Japanese word is read, for the user to correct."""
    found = P.readings(text.strip()[:60])
    guess = "".join(w.get("h") or w["o"] for w in found) if any(w.get("k") for w in found) else ""
    return {"reading": "" if re.search("[々一-鿿]", guess) else guess}  # a half-read word is no help


@app.post("/api/live/language")
def live_language(lang: str = Form("auto"), target: str = Form("zh")):
    try:
        L.retune(lang if lang in ("ja", "en") else "auto", "en" if target == "en" else "zh")
    except RuntimeError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.post("/api/live/stop")
def live_stop():
    L.stop()
    return {"ok": True}


def _live(work):
    try:
        return work(L.current())
    except RuntimeError as e:  # includes Gemini errors, which are written for the user
        raise HTTPException(400, str(e))
    except Exception as e:  # noqa: BLE001  network trouble: say so instead of a bare 500
        raise HTTPException(502, f"直播畫面讀取失敗（{type(e).__name__}），請再試一次。")


@app.post("/api/live/chat/frame")
def live_chat_frame(x: float = Form(...), y: float = Form(...), w: float = Form(...), h: float = Form(...)):
    """A still of the chat panel, taken from our own window (only the desktop program can look at it). The chat keeps
    moving; the words are boxed on this still, which then counts as a captured frame."""
    if not floating.host:
        raise HTTPException(400, "框選翻譯彈幕只有桌面程式可以用。")
    return {"id": _live(lambda session: session.keep(floating.host.grab((x, y, w, h))))}


@app.get("/api/live/video")
def live_video(token: str, sync: int = 1, height: int = 0):
    return StreamingResponse(_live(lambda s: s.play(token, bool(sync), height)), media_type="video/mp4",
                             headers={"Cache-Control": "no-store"})


@app.post("/api/live/video/stop")
def live_video_stop():
    L.stop_relay()
    return {"ok": True}


@app.post("/api/live/frame")
def live_frame(t: float = Form(0), height: int = Form(0)):
    return {"id": _live(lambda s: s.grab(t or None, height))}


@app.get("/api/live/frame/{frame}")
def live_frame_image(frame: str):
    png = _live(lambda s: s.frames.get(frame))
    if not png or not png.exists():
        raise HTTPException(404, "這張畫面已經過期，請重新擷取。")
    return FileResponse(png, media_type="image/png")


@app.post("/api/live/shot")
def live_shot(frame: str = Form(...), x: float = Form(...), y: float = Form(...), w: float = Form(...), h: float = Form(...)):
    return _live(lambda s: s.read_box(frame, (x, y, w, h)))


app.include_router(floating.router)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
