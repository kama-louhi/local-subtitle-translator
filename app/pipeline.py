"""Processing pipeline: get media -> Whisper transcription -> readings -> local LLM translation."""
import difflib
import gc
import glob
import html
import json
import os
import re
import shutil
import site
import subprocess
import sys
import threading
import traceback
import time
from types import SimpleNamespace
from pathlib import Path

import requests

import paths
import progress
import storage
import textfx
import words

ROOT = paths.HOME
DATA, DATA_WARNING = storage.startup_data_dir()  # changed at runtime by set_data_dir()

BROWSER_EXT = {".mp4", ".webm", ".m4v", ".mov", ".mp3", ".m4a", ".ogg", ".wav"}

WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "large-v3-turbo")
CPU_LIVE_MODEL = "small"  # for streams on a computer without a usable NVIDIA card
MAIN_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_URL = MAIN_URL  # the server in use: find_model() may move to one of our own
CUSTOM_OLLAMA = "OLLAMA_URL" in os.environ  # a server the user pointed us at is the only one we talk to
# Empty = choose automatically from free VRAM (8b needs ~6 GB, otherwise use 4b)
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "")
MODEL_BIG, MODEL_SMALL = "qwen3:8b", "qwen3:4b"


def free_vram_mb():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5).stdout
        return int(out.strip().splitlines()[0])
    except Exception:  # noqa: BLE001
        return 0


def loaded_model():
    """A translation model Ollama already has in memory (using it avoids a ~9 s reload), or None."""
    try:
        names = [m["name"] for m in requests.get(f"{OLLAMA_URL}/api/ps", timeout=5).json().get("models", [])]
    except Exception:  # noqa: BLE001
        return None
    want = [OLLAMA_MODEL] if OLLAMA_MODEL else [MODEL_BIG, MODEL_SMALL]
    return next((m for m in want if m in names), None)


def pick_model(spare=0):
    """spare: MB that must stay free beside the larger model."""
    if OLLAMA_MODEL:
        return OLLAMA_MODEL
    try:  # unload whatever Ollama holds so the measurement is honest
        for m in requests.get(f"{OLLAMA_URL}/api/ps", timeout=5).json().get("models", []):
            requests.post(f"{OLLAMA_URL}/api/generate", json={"model": m["name"], "keep_alive": 0}, timeout=30)
        time.sleep(1.5)
    except Exception:  # noqa: BLE001
        pass
    return MODEL_BIG if free_vram_mb() >= 6300 + spare else MODEL_SMALL


# ---------------------------------------------------------------- CUDA DLLs (Windows)
def _register_cuda_dlls():
    roots = [sys._MEIPASS] if getattr(sys, "frozen", False) else site.getsitepackages()
    for sp in roots:
        for d in glob.glob(os.path.join(sp, "nvidia", "*", "bin")):
            try:
                os.add_dll_directory(d)
            except (OSError, AttributeError):
                pass
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")


_register_cuda_dlls()


def ffmpeg_exe():
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def ffmpeg_dir():
    """yt-dlp wants a folder containing a binary literally named ffmpeg(.exe)."""
    exe = ffmpeg_exe()
    if Path(exe).stem.lower() == "ffmpeg":
        return str(Path(exe).parent)
    tools = ROOT / "tools"
    tools.mkdir(exist_ok=True)
    target = tools / "ffmpeg.exe"
    if not target.exists():
        shutil.copy(exe, target)
    return str(tools)


# ---------------------------------------------------------------- job storage
_lock = threading.Lock()


def job_dir(job_id):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", job_id):  # never let an id walk out of the data folder
        raise ValueError("影片編號不正確")
    return DATA / job_id


# ---------------------------------------------------------------- deleting
DELETED = "deleted"  # marker file: this folder is waiting to be removed
_cancelled = set()


class Cancelled(BaseException):
    """The video being processed was deleted. Not an Exception, so error fallbacks don't swallow it."""


def _remove_folder(d):
    """Remove a video's folder. If a file is still held open, leave the marker so it is retried later."""
    for _ in range(15):
        if not d.exists():
            return True
        try:
            (d / DELETED).touch()
        except OSError:
            pass
        shutil.rmtree(d, ignore_errors=True)
        if d.exists():
            gc.collect()
            time.sleep(0.2)
    if d.exists():
        (d / DELETED).touch()
    return not d.exists()


def delete_job(job_id):
    """-> False if some files could not be removed yet (they are removed as soon as they are released)."""
    d = job_dir(job_id)
    if not (d / "job.json").exists() and not (d / DELETED).exists():  # only ever remove folders this app made
        return True
    with _cv:
        if job_id in _queue:
            _queue.remove(job_id)
        running = _current[0] == job_id
        if running:  # the worker stops at its next progress report, then removes the folder
            _cancelled.add(job_id)
            (d / DELETED).touch()
    return False if running else _remove_folder(d)


def purge_deleted():
    for marker in DATA.glob("*/" + DELETED):
        if marker.parent.name != _current[0]:
            _remove_folder(marker.parent)


def load_job(job_id):
    p = job_dir(job_id) / "job.json"
    if not p.exists() or (p.parent / DELETED).exists():
        return None
    with _lock:
        job = json.loads(p.read_text(encoding="utf-8"))
    media = job.get("media")
    if media and not os.path.exists(media):  # the folder was moved by hand: look next to job.json
        local = p.parent / os.path.basename(media)
        if local.exists():
            job["media"] = str(local)
    return job


def save_job(job):
    if job["id"] in _cancelled:
        raise Cancelled(job["id"])
    progress.track(job)
    d = job_dir(job["id"])
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / "job.json.tmp"
    with _lock:
        tmp.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, d / "job.json")


def list_jobs():
    out = []
    for p in DATA.glob("*/job.json"):
        if (p.parent / DELETED).exists():
            continue
        try:
            j = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        out.append({k: j.get(k) for k in ("id", "title", "status", "stage", "progress", "overall", "created", "lang", "message")})
    out.sort(key=lambda j: j.get("created") or 0, reverse=True)
    for j in out:
        _queue_msg(j)
    return out


def _queue_msg(j):
    live = sys.modules.get("live")
    if j.get("status") == "queued" and live and live.running():
        j["message"] = "正在跟看直播，停止直播後開始處理"
    elif j.get("status") == "queued":
        n = queue_ahead(j["id"])
        if n:
            j["message"] = f"前面還有 {n} 部影片在處理"


def set_stage(job, stage, progress=0.0, message=""):
    job["stage"] = stage
    job["progress"] = progress
    job["message"] = message
    save_job(job)


# ---------------------------------------------------------------- step 1: media
def _download_share(info, done):
    """Position in the whole download: the picture (big) comes first, then the sound (small)."""
    video, audio = info.get("vcodec") not in (None, "none"), info.get("acodec") not in (None, "none")
    if video and not audio:
        return done * 0.85
    if audio and not video:
        return 0.85 + done * 0.15
    return done


def _convert(job, args, out):
    """Run ffmpeg and report how far through the file it is. -> True on success."""
    probe = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", args[0]], capture_output=True, text=True,
                           encoding="utf-8", errors="replace").stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", probe)
    total = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0
    cmd = [ffmpeg_exe(), "-y", "-loglevel", "error", "-nostats", "-progress", "pipe:1", "-i", *args, str(out)]
    last = 0.0
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace") as p:
        try:
            for line in p.stdout:
                key, _, value = line.strip().partition("=")
                if key == "out_time_us" and value.isdigit() and total and time.time() - last > 0.5:
                    last = time.time()
                    job["progress"] = min(int(value) / 1e6 / total, 1.0)
                    save_job(job)
        except BaseException:
            p.kill()  # don't wait for the whole conversion of a deleted video
            raise
    return p.returncode == 0

HEIGHTS = (2160, 1440, 1080, 720, 480, 360)


def _download(job, url, folder, height):
    """Download the video at (at most) the asked height -> (file, what yt-dlp says about it)."""
    set_stage(job, "download", 0, "下載影片中…")
    import yt_dlp

    last = [0.0]

    def hook(s):
        if s.get("status") == "downloading":
            total = s.get("total_bytes") or s.get("total_bytes_estimate") or 0
            if total and time.time() - last[0] > 0.4:
                last[0] = time.time()
                job["progress"] = _download_share(s.get("info_dict") or {}, s.get("downloaded_bytes", 0) / total)
                save_job(job)

    fit = f"[height<={height}]"
    opts = {
        # H.264 plays everywhere; above 1080p YouTube only offers other codecs, so take the picture size first there
        "format": (f"bv*[vcodec^=avc1]{fit}+ba[ext=m4a]/bv*{fit}+ba/b" if height <= 1080 else f"bv*{fit}+ba/b"),
        "merge_output_format": "mp4",
        "outtmpl": str(folder / "media.%(ext)s"),
        "ffmpeg_location": ffmpeg_dir(),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [hook],
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)  # look first: downloading a live stream never ends
        if info.get("is_live"):
            raise RuntimeError("這是正在進行中的直播。請切到最上排的「直播」跟看，或等直播結束再新增。")
        info = ydl.process_ie_result(info, download=True)
    files = [f for f in folder.glob("media.*") if f.suffix not in (".part", ".ytdl")]
    if not files:
        raise RuntimeError("下載失敗，找不到影片檔。")
    return files[0], info


def explain(e):
    """The wording of a failure as the user is shown it."""
    if "not a bot" in str(e):
        return "YouTube 暫時擋下了這個網路的讀取（要求確認不是機器人）。請隔一陣子再試；有開 VPN 先關掉。"
    return str(e)


def _playable(job, media, folder):
    """A file the built-in player can open: converted if the downloaded or given one is not."""
    if media.suffix.lower() in BROWSER_EXT:
        return media
    set_stage(job, "remux", 0, "轉換成瀏覽器可播放的格式…")
    out = folder / "media.mp4"
    tail = ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
    if not _convert(job, [str(media), "-map", "0:v:0?", "-map", "0:a:0?", "-c:v", "copy", *tail], out):
        # video codec not mp4-friendly: re-encode
        if not _convert(job, [str(media), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", *tail], out):
            raise RuntimeError("影片格式轉換失敗。")
    return out


def change_quality(job):
    """Fetch the video again at job["requality"] and swap it in. The old file stays until the new one is ready."""
    d = job_dir(job["id"])
    folder = d / "quality"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    height = job["requality"]
    try:
        media, info = _download(job, job["source"].strip().strip('"'), folder, height)
        media = _playable(job, media, folder)
        new = d / f"media-{height}-{int(time.time())}{media.suffix}"
        media.replace(new)
        old = Path(job.get("media") or "")
        job.update(media=str(new), height=height, real_height=info.get("height"), media_v=int(time.time()))
        save_job(job)
        if old.parent == d and old != new:
            try:
                old.unlink(missing_ok=True)
            except OSError:  # still being played: it goes when the video is deleted
                pass
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def acquire_media(job):
    src = job["source"].strip().strip('"')
    d = job_dir(job["id"])
    if re.match(r"^https?://", src):
        media, info = _download(job, src, d, job.get("height") or 1080)
        job["title"] = info.get("title") or job["title"]
        job["is_music"] = "Music" in (info.get("categories") or [])
        job["real_height"] = info.get("height")
    else:
        p = Path(src) if src else None
        uploaded = list(d.glob("upload.*"))
        if uploaded:
            p = uploaded[0]
        if not p or not p.exists():
            raise RuntimeError(f"找不到檔案：{src}")
        if job.get("title") in (None, "", job["source"]):  # typed path: show the file name instead
            job["title"] = p.stem
        media = p

    media = _playable(job, media, d)
    job["media"] = str(media)
    save_job(job)


# ---------------------------------------------------------------- step 2a: subtitles provided with the video
def _pick_sub_lang(subs, want, video_lang):
    """Key of an uploader-provided subtitle track in the spoken language (ja / en), or None."""
    base = (want if want in ("ja", "en") else (video_lang or "")).split("-")[0]
    for b in ([base] if base else ["ja", "en"]):
        if b not in ("ja", "en"):
            continue
        keys = [k for k in subs if k == b or k.startswith(b + "-")]
        if keys:
            return b if b in keys else keys[0]
    return None


_KANJI = re.compile(r"[一-鿿々]")


def _compact(text):
    return "".join(text.replace("\u200b", "").split())


def _overlaps(x, y):
    """y is on screen for most of the time x is."""
    return min(x[1], y[1]) - max(x[0], y[0]) > 0.7 * (x[1] - x[0])


def _merge_karaoke(cues):
    """Karaoke-style subtitles redraw each line many times (colour sweep, several layers), reveal it a few
    characters at a time, and often add a kana reading above it. -> one cue per line. Ordinary subtitles come back unchanged.
    cues: (start, end, text, position)"""
    cues = sorted(cues, key=lambda c: c[0])
    lines, latest = [], {}
    for a, b, text, pos in cues:
        key = (pos, " ".join(text.replace("​", "").split()))
        if not key[1]:
            continue
        line = latest.get(key)
        if line and a <= line[1] + 0.3:
            line[1] = max(line[1], b)
        else:
            latest[key] = line = [a, b, key[1], pos]
            lines.append(line)
    grown, showing = [], {}  # a line revealed bit by bit: keep only its longest form
    for line in lines:
        prev = showing.get(line[3])
        if prev and line[0] <= prev[1] + 0.3 and _compact(line[2]).startswith(_compact(prev[2])):
            prev[1], prev[2] = max(prev[1], line[1]), line[2]
        else:
            showing[line[3]] = line
            grown.append(line)
    lines = grown
    if len(cues) < 3 * len(lines):
        return [c[:3] for c in cues]
    kanji = {}  # position -> share of its lines that contain kanji
    for pos in {x[3] for x in lines}:
        track = [x for x in lines if x[3] == pos]
        kanji[pos] = sum(bool(_KANJI.search(x[2])) for x in track) / len(track)

    def is_reading(x):
        return kanji[x[3]] < 0.1 and any(kanji[y[3]] > 0.4 and _overlaps(x, y) for y in lines)

    kept = []
    for x in lines:  # the same words drawn at a second position (shadow, glow) count once
        if not is_reading(x) and not any(
                y[3] != x[3] and _compact(y[2]) == _compact(x[2]) and _overlaps(x, y) for y in kept):
            kept.append(x)
    return [tuple(x[:3]) for x in kept]


def _parse_json3(raw):
    out = []
    for e in json.loads(raw).get("events", []):
        text = "".join(x.get("utf8", "") for x in e.get("segs") or [])
        if text.strip() and "tStartMs" in e:
            a = e["tStartMs"] / 1000
            out.append((a, a + e.get("dDurationMs", 2000) / 1000, text, e.get("wpWinPosId")))
    return _merge_karaoke(out)


def _parse_vtt(raw):
    def sec(t):
        v = 0.0
        for part in t.replace(",", ".").split(":"):
            v = v * 60 + float(part)
        return v

    out = []
    for block in re.split(r"\n\s*\n", raw.replace("\r", "")):
        lines = block.split("\n")
        for i, line in enumerate(lines):
            m = re.match(r"\s*([\d:.,]+)\s*-->\s*([\d:.,]+)", line)
            if m:
                text = "\n".join(lines[i + 1:])
                if text.strip():
                    out.append((sec(m[1]), sec(m[2]), text, None))
                break
    return _merge_karaoke(out)


def _to_segments(cues, lang):
    segs = []
    for a, b, text in sorted(cues, key=lambda c: c[0]):
        text = html.unescape(re.sub(r"<[^>]+>", "", text)).replace("​", "")
        parts = [p.strip() for p in text.split("\n") if p.strip()]
        text = ("" if lang == "ja" else " ").join(parts)
        if not text:
            continue
        if segs and segs[-1]["end"] > a:  # overlapping cues
            segs[-1]["end"] = max(segs[-1]["start"] + 0.3, a)
        seg = {"id": len(segs), "start": round(a, 2), "end": round(b, 2), "text": text}
        if lang == "ja":
            seg["words"] = readings(text)
        segs.append(seg)
    return segs


def _messy(segs):
    """Effects we could not tidy up: the track is mostly split-second flashes or one or two characters."""
    if len(segs) < 30:
        return False
    flashes = sum(s["end"] - s["start"] < 0.5 for s in segs)
    scraps = sum(len(_compact(s["text"])) <= 2 for s in segs)
    return max(flashes, scraps) > 0.5 * len(segs)


def fetch_subtitles(job):
    """Use subtitles the uploader provided (not YouTube's auto captions). True if segments were filled."""
    job["subs"] = ""
    job.pop("cc_rejected", None)
    src = job["source"].strip().strip('"')
    if not job.get("use_subs", True) or not re.match(r"^https?://", src):
        return False
    set_stage(job, "subs", 0, "檢查影片有沒有原生字幕…")
    try:
        import yt_dlp
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noplaylist": True}) as ydl:
            info = ydl.extract_info(src, download=False)
            subs = {k: v for k, v in (info.get("subtitles") or {}).items() if k != "live_chat"}
            key = _pick_sub_lang(subs, job.get("lang_pref"), info.get("language"))
            if not key:
                return False
            tracks = {t.get("ext"): t["url"] for t in subs[key] if t.get("url")}
            ext = "json3" if "json3" in tracks else "vtt"
            if ext not in tracks:
                return False
            raw = ydl.urlopen(tracks[ext]).read().decode("utf-8")
        lang = key.split("-")[0]
        segs = _to_segments(_parse_json3(raw) if ext == "json3" else _parse_vtt(raw), lang)
    except Exception as e:  # noqa: BLE001  (subtitles are optional: fall back to Whisper)
        print("[subs] unavailable:", e)
        return False
    if not segs:
        return False
    if _messy(segs):
        print(f"[subs] {key}: {len(segs)} unreadable lines, using speech recognition instead")
        job["cc_rejected"] = True
        save_job(job)
        return False
    job.update(lang=lang, segments=segs, subs=key, duration=info.get("duration"))
    save_job(job)
    return True


# ---------------------------------------------------------------- step 2b: transcribe
def _load_whisper(live=False):
    """-> (model, "GPU" or "CPU"), whatever the computer has. live: it has to keep up with a running stream."""
    import numpy as np
    from faster_whisper import WhisperModel

    def load(name, device, kind):
        return WhisperModel(name, device=device, compute_type=kind, download_root=storage.whisper_root())

    for kind in ("int8_float16", "float16"):  # the first needs about 1 GB less memory and hears as well
        try:
            model = load(WHISPER_MODEL, "cuda", kind)
            # an old driver, a missing library or too little memory may only show once the card is put to work
            list(model.transcribe(np.zeros(16000, dtype="float32"), language="en", beam_size=1, without_timestamps=True)[0])
            return model, "GPU"
        except Exception as e:  # noqa: BLE001
            print(f"[whisper] graphics card not usable ({kind}):", e)
            if "CUDA-capable device" in str(e):  # there is none: no use trying again
                break
    model = None
    gc.collect()
    # on the processor the large model is slower than speech itself: a stream needs the small one
    name = CPU_LIVE_MODEL if live and "WHISPER_MODEL" not in os.environ else WHISPER_MODEL
    print("[whisper] using the processor:", name)
    return load(name, "cpu", "int8"), "CPU"


# stock phrases Whisper invents over instrumental parts when nothing is filtered out
ALIKE = 0.6  # how alike (by sound) two hearings must be for a prompted word to be believed
# Credits that recognition invents over music or noise (learnt from video subtitles): nobody says them
_CREDITS = re.compile(r"^(作詞|作曲|編曲)([・･、,/／&＆ 　]*(作詞|作曲|編曲))*([ 　:：・]*初音ミク|([・･、,/／&＆ 　]+(作詞|作曲|編曲))+[ 　:：]*\S{0,12})[。.!！]*$")
_MADE_UP = re.compile(r"^(ご(清|視)聴(頂き|いただき)?ありがとうございま(した|す)|チャンネル登録.{0,12}|thanks? (you )?for watching)[。.!！]*$|"
                      + _CREDITS.pattern, re.I)


def _heard_as(text):
    return re.sub(r"\W", "", words._sound("".join(w.get("h", w["o"]) for w in readings(text)))).lower()


def honest(text, hear_plain):
    """Recognition told to expect the user's words also "hears" them in laughter, music and noise. A text with a listed
    word is checked against the same sound heard without that hint (hear_plain() -> text): it stands if both sound
    alike, otherwise what was heard unprompted does."""
    if not words.any_written(text):
        return text
    plain = hear_plain().strip()
    alike = difflib.SequenceMatcher(None, _heard_as(text), _heard_as(plain), autojunk=False).ratio()
    return text if alike >= ALIKE else "" if _MADE_UP.match(plain) else plain


def song_mode(job):
    """"music" chosen by the user, or "auto" and YouTube lists the video as music."""
    sound = job.get("sound", "auto")
    return sound == "music" or (sound == "auto" and bool(job.get("is_music")))


def _transcribe_song(model, media, opts):
    """The voice filter drops most singing, so recognize everything from where the voice first appears
    (a long instrumental intro would otherwise spoil the first half minute).
    -> (segments, info, seconds skipped, total seconds)"""
    from faster_whisper.audio import decode_audio
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    audio = decode_audio(media, sampling_rate=16000)
    voice = get_speech_timestamps(audio, VadOptions(threshold=0.15, min_silence_duration_ms=2000, speech_pad_ms=0))
    skip = max(0.0, voice[0]["start"] / 16000 - 2.0) if voice else 0.0
    segments, info = model.transcribe(audio[int(skip * 16000):], vad_filter=False, word_timestamps=True, **opts)
    return segments, info, skip, len(audio) / 16000


# ---------------------------------------------------------------- Japanese and English in one video
# Whisper picks one language per file and silently drops (or mangles) long stretches of the other one.
def _language_runs(job, model, audio, wanted):
    """-> (main language, [(first sample, last sample, language)]) when both Japanese and English are clearly
    spoken, otherwise None (the video is then recognized in one go, as usual)."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    if wanted not in (None, "ja", "en"):
        return None
    pieces = get_speech_timestamps(audio, VadOptions(min_silence_duration_ms=500, speech_pad_ms=300))
    set_stage(job, "transcribe", 0, "檢查有沒有夾雜其他語言…")
    labels, spoken, last_save = [], {}, time.time()
    for i, c in enumerate(pieces):
        label = None
        if c["end"] - c["start"] >= 16000:  # under a second the guess is unreliable
            probs = dict(model.detect_language(audio[c["start"]:c["end"]])[2])
            label = next((k for k in ("ja", "en") if probs.get(k, 0) >= 0.8), None)
        if label:
            spoken[label] = spoken.get(label, 0) + c["end"] - c["start"]
        labels.append(label)
        if time.time() - last_save > 1.0:
            last_save = time.time()
            job["progress"] = (i + 1) / len(pieces) * 0.2
            save_job(job)
    if len(spoken) < 2:
        return None
    main = wanted or max(spoken, key=spoken.get)
    current = next(x for x in labels if x)
    runs = []
    for c, label in zip(pieces, labels):  # unsure pieces stay with what came before them
        current = label or current
        if runs and runs[-1][2] == current:
            runs[-1][1] = c["end"]
        else:
            runs.append([c["start"], c["end"], current])
    return main, [tuple(r) for r in runs]


def _transcribe_runs(model, audio, runs, opts):
    for a, b, lang in runs:
        segments, _info = model.transcribe(audio[a:b], vad_filter=True, vad_parameters={"min_silence_duration_ms": 500},
                                           **dict(opts, language=lang))
        for s in segments:
            if not _MADE_UP.match(s.text.strip()):
                yield SimpleNamespace(start=a / 16000 + s.start, end=min(a / 16000 + s.end, b / 16000), text=s.text, lang=lang)


def _plain(model, audio, lang):
    """One short stretch of sound, recognized without any hint."""
    segments, _info = model.transcribe(audio, language=lang, vad_filter=False, condition_on_previous_text=False,
                                       beam_size=5, without_timestamps=True)
    return ("" if lang == "ja" else " ").join(s.text.strip() for s in segments)


def line_lang(job, seg):
    """Language of one line: lines in the video's other language carry their own."""
    return seg.get("lang") or job.get("lang")


def transcribe(job):
    set_stage(job, "transcribe", 0, "載入語音辨識模型…（第一次會下載約 1.6 GB）")
    model, dev = _load_whisper()
    lang = job.get("lang_pref")
    lang = None if lang in (None, "", "auto") else lang
    opts = {"language": lang, "condition_on_previous_text": False, "beam_size": 5, "hotwords": words.hotwords()}
    song = song_mode(job)
    mixed = None
    if song:
        segments, info, offset, duration = _transcribe_song(model, job["media"], opts)
        main = info.language
    else:
        from faster_whisper.audio import decode_audio
        audio = decode_audio(job["media"], sampling_rate=16000)
        offset, duration = 0.0, len(audio) / 16000
        mixed = _language_runs(job, model, audio, lang)
        if mixed:
            main, runs = mixed
            segments = _transcribe_runs(model, audio, runs, opts)
        else:
            segments, info = model.transcribe(audio, vad_filter=True,
                                              vad_parameters={"min_silence_duration_ms": 500}, **opts)
            main = info.language
    job["lang"] = main
    job["duration"] = duration
    job["segments"] = []
    set_stage(job, "transcribe", 0, f"辨識歌詞中（{dev}）…" if song else f"辨識語音中（{dev}）…")
    last_save = time.time()
    sound = None if song else audio
    for s in segments:
        text, spoken = s.text.strip(), s.lang if mixed else job["lang"]
        if opts["hotwords"] and words.any_written(text):
            if sound is None:
                from faster_whisper.audio import decode_audio
                sound = decode_audio(job["media"], sampling_rate=16000)
            clip = sound[max(0, int((s.start + offset - 0.2) * 16000)):int((s.end + offset + 0.2) * 16000)]
            text = honest(text, lambda: _plain(model, clip, spoken))
        if not text or _CREDITS.match(text) or (song and (s.end - s.start < 0.3 or _MADE_UP.match(text))):
            continue
        seg = {"id": len(job["segments"]), "start": round(s.start + offset, 2), "end": round(s.end + offset, 2), "text": text}
        if spoken != job["lang"]:
            seg["lang"] = spoken
        if spoken == "ja":
            seg["words"] = readings(text)
        job["segments"].append(seg)
        job["progress"] = min((s.end + offset) / max(duration, 1), 1.0)
        if time.time() - last_save > 1.0:
            last_save = time.time()
            save_job(job)
    save_job(job)
    del model
    gc.collect()


# ---------------------------------------------------------------- readings (furigana / romaji)
_kks = None
_KANJI = re.compile(r"[一-鿿㐀-䶿々〆ヶ]")
_JP = re.compile(r"[぀-ヿ一-鿿㐀-䶿々〆ヶー]")
# pykakasi reads the 飯食 of ご飯食べる as one word, はんしょく: take 飯 out first
_MEAL = re.compile(r"ご飯|(?<!御)飯(?=食べ)")


def readings(text):
    """Split into words: {o: original, h: hiragana, r: romaji, k: has kanji, j: is japanese}."""
    global _kks
    if _kks is None:
        import pykakasi
        _kks = pykakasi.kakasi()
    own = words.split(text)
    if own:
        before, matched, entry, after = own
        hira = "".join(x["hira"] for x in _kks.convert(entry["reading"]))
        w = {"o": matched, "h": hira, "r": "".join(x["hepburn"] for x in _kks.convert(entry["reading"])), "j": 1}
        if _KANJI.search(matched):
            w["k"] = 1
        return (readings(before) if before else []) + [w] + (readings(after) if after else [])
    meal = _MEAL.search(text)
    if meal:
        word = ("ご飯", "ごはん", "gohan") if meal.group() == "ご飯" else ("飯", "めし", "meshi")
        before, after = text[:meal.start()], text[meal.end():]
        return ((readings(before) if before else []) + [dict(zip("ohr", word), k=1)]
                + (readings(after) if after else []))
    out = []
    for it in _kks.convert(text):
        o = it["orig"]
        if not o:
            continue
        if o.startswith("今日は") and it["hira"].startswith("こんにちは"):  # pykakasi misreads 今日は as a greeting
            out.append({"o": "今日", "h": "きょう", "r": "kyou", "k": 1})
            out.append({"o": "は", "h": "は", "r": "wa"})
            rest = o[3:]
            if rest:
                out.extend(readings(rest))
            continue
        w = {"o": o}
        if _JP.search(o):
            w["h"] = it["hira"]
            w["r"] = it["hepburn"]
            if _KANJI.search(o):
                w["k"] = 1
        out.append(w)
    return out


# ---------------------------------------------------------------- step 3: translate
class OllamaGone(RuntimeError):
    """The local translator cannot be used: nothing must be taken for translated."""


GONE = "本機翻譯引擎（Ollama）停掉了，重新啟動也沒有回應。確認 Ollama 後按「重試」接著翻。"
NOT_INSTALLED = "還沒安裝本機翻譯用的 Ollama：到 https://ollama.com 下載安裝後按「重試」。"
_DROPPED = (requests.ConnectionError, requests.exceptions.ChunkedEncodingError)
_reviving = threading.Lock()
_choosing = threading.RLock()


class _Missing(Exception):
    """The server answered that it has no such model."""


def _ollama_up():
    try:
        return requests.get(f"{OLLAMA_URL}/api/version", timeout=3).ok
    except requests.RequestException:
        return False


def revive_ollama(grace=8, wait=30):
    """Ollama stopped answering: give it `grace` seconds to come back by itself (it restarts when it updates), then
    start it. -> does it answer now?"""
    with _reviving:
        for second in range(grace + wait):
            if _ollama_up():
                return True
            if second == grace:
                print("[translate] starting Ollama again", flush=True)
                if not storage.start_ollama(OLLAMA_URL):
                    break
            time.sleep(1)
        return _ollama_up()


def installed_models():
    """Names of the translation models the running Ollama offers."""
    names = storage.server_models(OLLAMA_URL)
    if names is None and revive_ollama(grace=0):
        names = storage.server_models(OLLAMA_URL)
    if names is None:
        installed = CUSTOM_OLLAMA or storage.ollama_exe()
        raise OllamaGone("連不到 Ollama。請確認 Ollama 有在執行，再按「重試」。" if installed else NOT_INSTALLED)
    return names


def _use(url):
    global OLLAMA_URL
    OLLAMA_URL = url


def find_model(model):
    """Move to a server that offers `model`, if this computer has it anywhere: the one in use, the usual one, or one
    of our own reading the folder the model is in. -> the names offered by the server now in use."""
    with _choosing:
        names = installed_models()
        if model in names or CUSTOM_OLLAMA:
            return names
        if OLLAMA_URL != MAIN_URL and model in (storage.server_models(MAIN_URL) or ()):
            _use(MAIN_URL)
        else:
            folder = storage.model_elsewhere(model)
            url = folder and storage.serve_models(folder, model)
            if not url:
                return names
            _use(url)
        return installed_models()


def unseen_model(model):
    """The complaint when the model is on this computer but the running Ollama looks in another folder, else ""."""
    folder = storage.model_elsewhere(model)
    return folder and f"Ollama 讀不到翻譯模型（模型在 {folder}）。請結束 Ollama 後重開本程式。"


def download_model(model, progress):
    """Fetch `model` through Ollama, calling progress(fraction) as it comes. A folder chosen in the settings gets it
    even when the Ollama already running keeps its models somewhere else."""
    with _choosing:
        folder = storage.chosen_models()
        url = folder and not CUSTOM_OLLAMA and storage.serve_models(folder, model)
        if url:
            _use(url)
    try:
        with requests.post(f"{OLLAMA_URL}/api/pull", json={"name": model}, stream=True, timeout=None) as r:
            for line in r.iter_lines():
                if not line:
                    continue
                m = json.loads(line)
                if m.get("error"):
                    raise OllamaGone(f"翻譯模型下載失敗：{m['error']}")
                if m.get("total"):
                    progress(m.get("completed", 0) / m["total"])
    except requests.RequestException as e:
        raise OllamaGone(f"翻譯模型下載失敗：{e}")
    if model not in installed_models():
        raise OllamaGone("翻譯模型下載沒有完成。確認網路後按「重試」。")


def _ensure_ollama_model(job, model):
    if model in find_model(model):
        return
    if unseen_model(model):  # downloading it a second time, somewhere else, would help nobody
        raise OllamaGone(unseen_model(model))
    set_stage(job, "model", 0, f"下載翻譯模型 {model}…")

    def progress(done):
        job["progress"] = done
        save_job(job)

    download_model(model, progress)


_cc = None


def to_trad(s):
    global _cc
    if _cc is None:
        import opencc
        _cc = opencc.OpenCC("s2twp")
    return _cc.convert(s)


SCHEMA = {"type": "object", "required": ["t"], "properties": {"t": {"type": "array", "items": {
    "type": "object", "required": ["id", "src", "zh"],
    # src is echoed back so a translation that slid onto the wrong id can be detected
    "properties": {"id": {"type": "integer"}, "src": {"type": "string"}, "zh": {"type": "string"}}}}}}


def _same_line(a, b):
    norm = lambda t: re.sub(r"\W+", "", t).lower()
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio() >= 0.8


def _chat(model, messages, fmt=None, max_tokens=200, on_text=None):
    body = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": False,
        "keep_alive": "5m",
        # num_predict caps runaway generation (small models sometimes loop forever)
        "options": {"temperature": 0.2, "num_ctx": 4096, "num_predict": max_tokens, "repeat_penalty": 1.1},
    }
    if fmt:
        body["format"] = fmt
    for again in (True, False):  # one more go after putting right what was wrong
        try:
            return _post_chat(body, on_text)
        except _DROPPED:
            if not (again and revive_ollama()):
                raise OllamaGone(GONE)
        except _Missing:  # the server has changed under us (Ollama restarted itself, say)
            if not (again and model in find_model(model)):
                raise OllamaGone(unseen_model(model) or GONE)


def _check(r):
    if r.status_code == 404:
        raise _Missing()
    r.raise_for_status()


def _post_chat(body, on_text):
    if not on_text:
        r = requests.post(f"{OLLAMA_URL}/api/chat", json=body, timeout=240)
        _check(r)
        return r.json()["message"]["content"]
    body["stream"] = True
    text = ""
    with requests.post(f"{OLLAMA_URL}/api/chat", json=body, timeout=240, stream=True) as r:
        _check(r)
        for line in r.iter_lines():
            if line:
                part = json.loads(line)
                if part.get("error"):
                    raise RuntimeError(part["error"])
                text += part.get("message", {}).get("content", "")
                on_text(text)
    return text


_KANA = re.compile(r"[぀-ゟ゠-ヺ]")


_CJK = re.compile(r"[぀-ヿ一-鿿]")


def target_of(job):
    """Language to translate into: "zh" (Traditional Chinese, Taiwan) or "en"."""
    return "en" if job.get("target") == "en" else "zh"


def finish(src, out, target):
    """Last touches on a translation: Taiwan wording for Chinese, laughter marks for both."""
    return textfx.with_www(src, to_trad(out) if target == "zh" else out.strip(), target)


def _good(out, src, target="zh"):
    """Reject empty output and output that is still Japanese (small models sometimes echo the input)."""
    if not out or not out.strip():
        return False
    if target == "en":
        return len(_CJK.findall(out)) <= 1
    if _KANA.search(src) and len(_KANA.findall(out)) > 1:
        return False
    return True



def _translate_one(model, src_name, text, target="zh"):
    if target != "en" and words.exact(text):
        return words.exact(text)
    if target == "en":
        msgs = [
            {"role": "system", "content": f"You are a subtitle translator. Translate the {src_name} line into natural, "
                                          "colloquial English and put it in the JSON field en. No Japanese or Chinese in en." + words.note(text)},
            {"role": "user", "content": "最強にかっこいい /no_think"}, {"role": "assistant", "content": '{"en": "Super cool"}'},
            {"role": "user", "content": "ちょっと待って /no_think"}, {"role": "assistant", "content": '{"en": "Wait a sec"}'},
            {"role": "user", "content": text + " /no_think"},
        ]
        return _ask_one(model, msgs, "en", text, target)
    lang = "日文" if src_name == "Japanese" else "英文"
    msgs = [
        {"role": "system", "content": f"你是字幕翻譯。把{lang}台詞翻成自然口語的台灣繁體中文，放在 JSON 的 zh 欄位。zh 裡不可以有日文假名。" + words.note(text)},
        {"role": "user", "content": "最強にかっこいい /no_think"}, {"role": "assistant", "content": '{"zh": "超級帥的"}'},
        {"role": "user", "content": "ちょっと待って /no_think"}, {"role": "assistant", "content": '{"zh": "等一下"}'},
        {"role": "user", "content": text + " /no_think"},
    ]
    return _ask_one(model, msgs, "zh", text, target)


def _ask_one(model, msgs, field, text, target):
    schema = {"type": "object", "required": [field], "properties": {field: {"type": "string"}}}
    for _ in range(2):
        try:
            out = str(json.loads(_chat(model, msgs, fmt=schema, max_tokens=120)).get(field, "")).strip()
        except OllamaGone:
            raise
        except Exception:  # noqa: BLE001
            continue
        if _good(out, text, target):
            return out
    return ""


def translate(job):
    segs = job.get("segments") or []
    if not segs:
        return
    target = target_of(job)
    if target == "en":
        for s in segs:
            if line_lang(job, s) == "en":  # already English: nothing to translate
                s.setdefault("zh", s["text"])
        if all("zh" in s for s in segs):
            save_job(job)
            return
    model = pick_model()
    _ensure_ollama_model(job, model)
    src_name = {"ja": "Japanese", "en": "English"}.get(job.get("lang"), "the source language")
    system = (
        f"You are a professional subtitle translator. Translate {src_name} subtitle lines into natural, "
        "colloquial Traditional Chinese as used in Taiwan (台灣繁體中文). Keep names consistent, keep the "
        "speaker's tone, translate slang naturally. Content is often YouTube / VTuber streams: "
        "スパチャ・スーパーチャット = SC（斗內）, 配信 = 直播, 草 = 笑死. "
        "Keep laughter in the translation (あはは = 啊哈哈, ふふ = 呵呵) and keep www / (笑) where the original has them. "
        "Translate every line fully, never drop content. Every input id must appear in the output exactly once. "
        "The zh field must be Chinese — never copy the original text, never leave Japanese kana in zh. "
        "In each item, src is an exact copy of the text with that id, and zh is the translation of that src only. "
        'Reply ONLY with JSON: {"t": [{"id": <id>, "src": "<original>", "zh": "<translation>"}, ...]}\n'
        'Example input: [{"id": 7, "text": "ちょっと待って"}, {"id": 8, "text": "最強にかっこいい"}]\n'
        'Example output: {"t": [{"id": 7, "src": "ちょっと待って", "zh": "等一下"}, {"id": 8, "src": "最強にかっこいい", "zh": "超級帥的"}]}'
    )
    if target == "en":
        system = (
            f"You are a professional subtitle translator. Translate {src_name} subtitle lines into natural, "
            "colloquial English. Keep names consistent, keep the speaker's tone, translate slang naturally. Content is "
            "often YouTube / VTuber streams: スパチャ = superchat, 配信 = stream, 草 / www = lol. Keep laughter. "
            "Translate every line fully, never drop content. Every input id must appear in the output exactly once. "
            "The en field must be English only. In each item, src is an exact copy of the text with that id, and en is "
            'the translation of that src only. Reply ONLY with JSON: {"t": [{"id": <id>, "src": "<original>", "en": "<translation>"}, ...]}\n'
            'Example input: [{"id": 7, "text": "ちょっと待って"}]\nExample output: {"t": [{"id": 7, "src": "ちょっと待って", "en": "Wait a sec"}]}'
        )
    schema = json.loads(json.dumps(SCHEMA).replace('"zh"', f'"{target}"'))
    into = "English" if target == "en" else "Traditional Chinese"
    tip = "" if model == MODEL_BIG or OLLAMA_MODEL else "（顯示卡記憶體不足，改用較小的 4B 模型；關掉遊戲可用 8B）"
    done = sum("zh" in s for s in segs)
    set_stage(job, "translate", done / len(segs), f"翻譯中 {done}/{len(segs)} 句（{model}）{tip}")
    batch = 15
    for i in range(0, len(segs), batch):
        chunk = segs[i:i + batch]
        if all("zh" in c for c in chunk):  # resumed job: already done
            continue
        context = segs[max(0, i - 4):i]
        user = ""
        if context:
            user += "Previous lines (context only, do NOT translate):\n" + "\n".join(c["text"] for c in context) + "\n\n"
        user += f"Translate these lines into {into}:\n" + json.dumps([{"id": c["id"], "text": c["text"]} for c in chunk], ensure_ascii=False)
        user += " /no_think"
        got = {}
        shown = [0.0, 0]  # last save time, lines of this batch reported so far

        def report(count):
            shown[1] = max(shown[1], min(count, len(chunk)))
            job["progress"] = (i + shown[1]) / len(segs)
            job["message"] = f"翻譯中 {i + shown[1]}/{len(segs)} 句（{model}）"

        def on_text(answer):
            done = answer.count("}") - (1 if answer.rstrip().endswith("]}") else 0)  # finished items so far
            if done > shown[1] and time.time() - shown[0] > 0.3:
                shown[0] = time.time()
                report(done)
                save_job(job)

        try:
            glossary = words.note("\n".join(c["text"] for c in chunk))
            data = json.loads(_chat(model, [{"role": "system", "content": system + glossary}, {"role": "user", "content": user}],
                                   fmt=schema, max_tokens=200 * len(chunk) + 100, on_text=on_text))
            texts = {c["id"]: c["text"] for c in chunk}
            for item in data.get("t", []):
                if (isinstance(item, dict) and item.get(target) and item.get("id") in texts
                        and _same_line(str(item.get("src", "")), texts[item["id"]])):
                    got[int(item["id"])] = str(item[target]).strip()
        except OllamaGone:
            raise
        except Exception as e:  # noqa: BLE001
            print("[translate] batch failed, falling back to single lines:", e)
        for k, c in enumerate(chunk):
            if "zh" in c:  # keep what is already there (e.g. edited by the user)
                continue
            zh = textfx.laugh(c["text"], target) or got.get(c["id"])
            if not _good(zh, c["text"], target):
                zh = _translate_one(model, src_name, c["text"], target) or zh or ""
            c["zh"] = finish(c["text"], zh, target)
            report(k + 1)
            save_job(job)


# ---------------------------------------------------------------- the word list has changed
_rewording = [0]  # translations being brought up to date right now


def reread(lines, entries):
    """New furigana for the lines that have one of these words -> did anything change?"""
    done = False
    for s in lines:
        if "words" in s and any(words.written(e, s["text"]) for e in entries):
            new = readings(s["text"])
            if new != s["words"]:
                s["words"], done = new, True
    return done


def words_changed(entries):
    """Finished videos show the new readings (running ones read the list as they go)."""
    for p in DATA.glob("*/job.json"):
        try:
            job = load_job(p.parent.name)
            if job and job.get("status") in ("done", "error") and reread(job.get("segments") or [], entries):
                save_job(job)
        except (OSError, ValueError, KeyError):
            traceback.print_exc()


def rewording():
    return _rewording[0]


def reword(job_id, entries, beside_live=False):
    """Translate again, in the background, the lines of one video that do not show a new word's translation. Lines the
    user has edited stay, and so does every old translation unless the new one really uses the word. -> how many.
    beside_live: a live stream holds the graphics card, with the translation model already in memory."""
    job = load_job(job_id)
    if not job or job.get("status") != "done" or target_of(job) != "zh":
        return 0
    todo = [(s["start"], s["text"]) for s in job.get("segments") or []
            if s.get("zh") and not s.get("edited") and words.unmet(entries, s["text"], s["zh"], to_trad)][:200]
    if todo:
        _rewording[0] += 1
        threading.Thread(target=_reword, args=(job_id, todo, entries, beside_live), daemon=True).start()
    return len(todo)


def _reword(job_id, todo, entries, beside_live):
    held = False
    try:
        if not beside_live:
            held = _gpu.acquire(timeout=600)
            if not held:
                return

        def line(start, text):
            job = load_job(job_id)
            if not job or job.get("status") != "done":
                return None, None
            return job, next((s for s in job["segments"] if s["start"] == start and s["text"] == text and not s.get("edited")), None)

        for start, text in todo:
            job, seg = line(start, text)
            if not seg:
                continue
            zh = translate_text(dict(job, lang=line_lang(job, seg)), text)
            if zh and not words.unmet(entries, text, zh, to_trad):
                job, seg = line(start, text)  # read again: the user may have been busy meanwhile
                if seg:
                    seg["zh"] = zh
                    save_job(job)
    except Exception:  # noqa: BLE001  the old translations are still there
        traceback.print_exc()
    finally:
        if held:
            _gpu.release()
        _rewording[0] -= 1


# ---------------------------------------------------------------- redo a single line
_gpu = threading.Lock()  # one heavy task at a time (worker job or single-line redo)


class Busy(RuntimeError):
    pass


def _whisper_clip(job, start, end):
    """Re-recognize one stretch of audio. VAD is off so speech over music is not skipped."""
    wav = job_dir(job["id"]) / "line.wav"
    a = max(0.0, start - 0.2)
    subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-ss", f"{a:.2f}", "-t", f"{end - a + 0.2:.2f}",
                    "-i", job["media"], "-vn", "-ac", "1", "-ar", "16000", str(wav)], capture_output=True, check=True)
    if free_vram_mb() < 2500:  # Whisper needs about 2 GB: only then unload the translation model
        pick_model()
    model, _ = _load_whisper()
    mid = (start + end) / 2
    lang = next((line_lang(job, s) for s in job.get("segments", []) if s["start"] <= mid < s["end"]), job.get("lang"))
    try:
        segments, _info = model.transcribe(str(wav), language=lang, vad_filter=False,
                                           condition_on_previous_text=False, beam_size=5, hotwords=words.hotwords())
        joiner = "" if lang == "ja" else " "
        text = joiner.join(s.text.strip() for s in segments).strip()
        return honest(text, lambda: _plain(model, str(wav), lang))
    finally:
        del model
        gc.collect()
        wav.unlink(missing_ok=True)


def translate_text(job, text):
    target = target_of(job)
    if target == "en" and not _CJK.search(text):
        return text
    zh = textfx.laugh(text, target)
    if not zh:
        model = loaded_model()
        if not model:
            model = pick_model()
            _ensure_ollama_model(job, model)
        src_name = {"ja": "Japanese", "en": "English"}.get(job.get("lang"), "the source language")
        zh = _translate_one(model, src_name, text, target)
    return finish(text, zh, target) if zh else ""


def redo_line(job, mode, engine, start, end, text):
    """Suggest new text / translation for one line. Nothing is saved: the user reviews it first.

    mode: 'asr' (listen again) or 'translate' (translate the given text)."""
    if not _gpu.acquire(blocking=False):
        raise Busy("正在處理其他影片，等它跑完再試。")
    try:
        note = ""
        if engine == "gemini":
            import gemini
            try:
                if mode == "asr":
                    text, zh = gemini.redo_audio(job, ffmpeg_exe(), job_dir(job["id"]), start, end)
                else:
                    zh = gemini.redo_text(job, text)
                return {"text": text, "zh": finish(text, zh, target_of(job))}
            except gemini.GeminiQuota as e:
                switch_to_local(None, e)
                note = SWITCHED
        if mode == "asr":
            text = _whisper_clip(job, start, end)
            if not text:
                raise RuntimeError("這段聽不到可辨識的聲音，可以把時間範圍拉寬再試。")
        return {"text": text, "zh": translate_text(job, text), **({"note": note} if note else {})}
    finally:
        _gpu.release()


def save_line(job, index, start, end, text, zh):
    segs = job["segments"]
    seg = segs[index]
    if text != seg["text"]:
        seg.pop("alt", None)  # translations into the other language belong to the old wording
    seg.update(start=round(start, 2), end=round(end, 2), text=text, zh=zh, asr=text, g=1, edited=1)
    if "ja" in (job.get("lang"), seg.get("lang")):
        seg["words"] = readings(text)
    segs.sort(key=lambda s: s["start"])
    for i, s in enumerate(segs):
        s["id"] = i
    save_job(job)


def insert_line(job, start, end, text, zh):
    """Add a line without touching the others. -> its index."""
    seg = {"id": 0, "start": round(start, 2), "end": round(end, 2), "text": text, "zh": zh, "asr": text, "g": 1, "edited": 1}
    if job.get("lang") == "ja" or re.search(r"[\u3040-\u30ff]", text):
        seg["words"] = readings(text)
    segs = job.setdefault("segments", [])
    segs.append(seg)
    segs.sort(key=lambda s: s["start"])
    for i, s in enumerate(segs):
        s["id"] = i
    save_job(job)
    return seg["id"]


def replace_lines(job, start, end, text, zh):
    """Replace every line whose middle falls in [start, end) with one line (or insert it). -> its index."""
    job["segments"] = [s for s in job["segments"] if not start <= (s["start"] + s["end"]) / 2 < end]
    return insert_line(job, start, end, text, zh)


def delete_line(job, index):
    del job["segments"][index]
    for i, s in enumerate(job["segments"]):
        s["id"] = i
    save_job(job)


# ---------------------------------------------------------------- worker
_queue = []
_cv = threading.Condition()


_current = [None]


def enqueue(job_id):
    with _cv:
        if job_id not in _queue and job_id != _current[0]:
            _queue.append(job_id)
        _cv.notify()


def queue_ahead(job_id):
    """How many jobs will run before this one (None if not queued)."""
    with _cv:
        if job_id not in _queue:
            return None
        return _queue.index(job_id) + (1 if _current[0] else 0)


def set_target(job, target):
    """Switch a finished video to the other translation language. Both versions are kept, so switching back is
    instant; only lines that were never translated into that language are translated (text only, timings stay)."""
    import shots
    old = target_of(job)
    if target == old:
        return
    missing = 0
    for seg in job.get("segments", []):
        alt = seg.pop("alt", {})
        if seg.get("zh"):
            alt[old] = seg["zh"]
        seg.pop("zh", None)
        if alt.get(target):
            seg["zh"] = alt.pop(target)
        else:
            missing += 1
        if alt:
            seg["alt"] = alt
    missing += shots.swap_language(job["id"], old, target)
    job["target"] = target
    if missing:
        job.update(retarget=True, status="queued", stage="queued", progress=0, message="排隊中…")
    save_job(job)
    if missing:
        enqueue(job["id"])


SWITCHED = "你的 Gemini 用量已經用完了，已自動改用本機完成。"


def switch_to_local(job, error):
    """Gemini has no quota left: carry on locally if the user allows it, otherwise let the error through."""
    import settings
    if not settings.get("auto_local"):
        raise error
    print("[gemini] quota used up, continuing locally", flush=True)
    if job is not None:
        job["notice"] = SWITCHED


def _translate_missing(job):
    """The text-only half of processing, used after the translation language changed."""
    import settings
    import shots
    if any("zh" not in s for s in job.get("segments", [])):
        if settings.use_gemini() and not (target_of(job) == "en" and job.get("lang") == "en"):
            import gemini
            try:
                gemini.translate_lines(job, save_job, set_stage, finish)
            except gemini.GeminiQuota as e:
                switch_to_local(job, e)
        if any("zh" not in s for s in job.get("segments", [])):
            translate(job)
    set_stage(job, "translate", 1.0, "翻譯畫面文字…")
    engine = "gemini" if settings.use_gemini() else "local"
    try:
        shots.translate_missing(job, engine)
    except Exception as e:  # noqa: BLE001
        import gemini
        if not isinstance(e, gemini.GeminiQuota):
            raise
        switch_to_local(job, e)
        shots.translate_missing(job, "local")


def _run(job_id):
    job = load_job(job_id)
    if not job:  # deleted while it was waiting
        return
    try:
        job["status"] = "running"
        if job.get("requality"):
            try:
                change_quality(job)
            except Cancelled:
                raise
            except Exception as e:  # noqa: BLE001  the video still plays as it was
                import traceback
                traceback.print_exc()
                job["notice"] = f"換畫質失敗，影片維持原本的畫質。（{type(e).__name__}）"
            del job["requality"]
            job["status"] = "done"
            set_stage(job, "done", 1.0, "完成")
            return
        if job.get("retarget"):
            _translate_missing(job)
            del job["retarget"]
            job["status"] = "done"
            set_stage(job, "done", 1.0, "完成")
            return
        if not job.get("media"):
            acquire_media(job)
        if not job.get("segments") and not fetch_subtitles(job):
            transcribe(job)
        if any("zh" not in s for s in job.get("segments", [])):
            import settings
            if settings.use_gemini():
                import gemini
                try:
                    missing = gemini.refine(job, ffmpeg_exe(), job_dir(job["id"]), save_job, set_stage, finish, readings)
                except gemini.GeminiQuota as e:
                    switch_to_local(job, e)
                    missing = True
                if missing:  # lines Gemini skipped -> local model fills them in
                    translate(job)
            else:
                translate(job)
        job["status"] = "done"
        set_stage(job, "done", 1.0, "完成")
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        job["status"] = "error"
        set_stage(job, job.get("stage", ""), job.get("progress", 0), f"錯誤：{explain(e)}")


def _worker():
    while True:
        with _cv:
            while not _queue:
                _cv.wait()
            job_id = _queue.pop(0)
            _current[0] = job_id
        try:
            while job_id not in _cancelled:  # whoever holds the graphics card may keep it for hours (a live stream)
                if _gpu.acquire(timeout=0.5):
                    try:
                        _run(job_id)
                    finally:
                        _gpu.release()
                    break
        except Cancelled:
            print("[delete] stopped processing", job_id)
        except Exception:  # noqa: BLE001  one broken video must not stop the queue
            import traceback
            traceback.print_exc()
        finally:
            with _cv:
                _current[0] = None
                deleted = job_id in _cancelled
            if deleted:
                gc.collect()
                _remove_folder(job_dir(job_id))
                _cancelled.discard(job_id)


def set_data_dir(new, move):
    """Switch the video folder (optionally taking the library along). Returns how many old folders were left behind."""
    global DATA, DATA_WARNING
    old = DATA.resolve()
    if new == old:
        return 0
    if new in old.parents or old in new.parents:
        raise ValueError("新舊資料夾不能互相包在一起，請選另一個資料夾。")
    if not _gpu.acquire(blocking=False):
        raise Busy("還有工作在進行中，做完再換資料夾。")
    try:
        with _cv:
            if _queue or _current[0]:
                raise Busy("還有影片在排隊或處理中，跑完才能換資料夾。")
        sources = storage.copy_library(old, new) if move else []
        DATA, DATA_WARNING = new, ""
        import settings
        settings.update(data_dir="" if new == storage.DEFAULT_DATA.resolve() else str(new))
        left = 0
        for src in sources:  # only after every copy succeeded
            shutil.rmtree(src, ignore_errors=True)
            left += src.exists()
        return left
    finally:
        _gpu.release()


def start_worker():
    purge_deleted()
    threading.Thread(target=_worker, daemon=True).start()
    # resume anything that was interrupted
    for j in list_jobs():
        if j["status"] in ("queued", "running"):
            full = load_job(j["id"])
            full["status"] = "queued"
            full["message"] = "排隊中…"
            save_job(full)
            enqueue(j["id"])
