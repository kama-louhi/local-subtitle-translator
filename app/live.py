"""Follow a live stream: pull its sound, cut it at pauses, recognize and translate each piece as it arrives.
A stream's archive (any finished YouTube video) can be followed the same way: nothing is downloaded first, the
subtitles are made a little ahead of wherever the viewer is.

Nothing here touches the video library; what was said is written to a text record (records.py) as it goes."""
import collections
import gc
import io
import queue
import re
import subprocess
import tempfile
import threading
import time
import traceback
import wave
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import requests

import gemini as G
import pipeline as P
import records
import settings as S
import shots as C
import textfx
import words

RATE = 16000
MAX_PIECE = 7.0      # never wait longer than this for a pause
PAUSE = 0.6          # silence that ends a sentence
KEEP_LINES = 300
BACKLOG = 5          # translations waiting; older ones are skipped so the subtitles stay current
RETRIES = 5          # reconnections in a row that did not last
IDLE_STOP = 90       # nobody has been watching for this long (page closed): stop and free the graphics card
# The synchronized picture is held back just long enough for the translation of what is said to be there by the time
# it is shown: as long as that has been measured to take, while following.
SYNC_START = 16      # seconds behind the broadcast, until enough has been measured
SYNC_START_GEMINI = 26   # the same while Gemini does the translating: requests are spaced out and take their time
SYNC_MIN, SYNC_MAX = 8, 40
NOW_BACK = 4         # how far behind the newest picture starts in a chosen quality
RESERVE = 12         # seconds of picture the player is given ahead of what it shows, at most
GEMINI_EVERY = 6     # seconds between requests: lines that arrive meanwhile go together (free keys allow few requests)
GEMINI_EVERY_DRAFTED = 20  # the same, when there is already a translation on screen
GEMINI_BATCH = 16
FRAMES = 4           # captured pictures kept while their text is being boxed

AHEAD = 90           # archive: seconds of subtitles prepared ahead of the viewer
RESUME = 45          # archive: start preparing again when less than this is left
KEEP_ARCHIVE = 4000
END = 15             # this close to the length of an archive, no more sound means it is over

_lock = threading.Lock()
_session = None


def _headers(info):
    return "".join(f"{k}: {v}\r\n" for k, v in (info.get("http_headers") or {}).items())


def _source(info):
    source = {"url": info.get("url"), "headers": _headers(info), "hls": "m3u8" in (info.get("protocol") or ""),
              "http": dict(info.get("http_headers") or {})}
    if info.get("protocol") == "http_dash_segments" and info.get("fragments"):
        base = info.get("fragment_base_url") or ""
        source["pieces"] = [f.get("url") or base + f.get("path", "") for f in info["fragments"]]
    return source


def _pictures(info):
    """{height: format} the app's own player and the screenshots can take the picture from. Sites like YouTube
    send picture and sound separately: then "separate" asks the player to add the sound stream."""
    best = {}
    for f in info.get("formats") or []:
        height = f.get("height") or 0
        if not f.get("url") or f.get("vcodec") == "none" or height > 1080:
            continue
        rank = (str(f.get("vcodec") or "").startswith("avc"), f.get("acodec") != "none", f.get("tbr") or 0)
        if height not in best or rank > best[height][0]:
            best[height] = (rank, f)
    return {h: dict(_source(f), separate=f.get("acodec") == "none") for h, (_, f) in best.items()}


def _choose(pictures, height):
    """The best picture not above `height` (else the smallest there is), or None."""
    if not pictures:
        return None
    fitting = [h for h in pictures if h <= height]
    return pictures[max(fitting) if fitting else min(pictures)]


def _input(source, back=1):
    """ffmpeg input arguments; back = how many pieces behind the newest one to start (HLS only)."""
    args = ["-rw_timeout", "15000000"] + (["-headers", source["headers"]] if source["headers"] else [])
    if source["hls"]:
        args += ["-live_start_index", str(-back)]
    return args + ["-i", source["url"]]


def _piece_at(source, when):
    """(number of the little file holding second `when`, seconds into it)."""
    number = max(0, min(len(source["pieces"]) - 1, int(when / source["each"])))
    return number, max(0.0, when - number * source["each"])


def _fetch(url, headers):
    r = requests.get(url, headers=headers, timeout=20)
    r.raise_for_status()
    return r.content


def _feed(source, first, into, done):
    """Pour the little files, one after another, into ffmpeg."""
    try:
        for url in source["pieces"][first:]:
            if done.is_set():
                break
            into.write(_fetch(url, source["http"]))
    except (OSError, ValueError, requests.RequestException) as e:  # ffmpeg stopped listening, or the network failed
        if not done.is_set():
            print("[live] reading the archive stopped:", type(e).__name__)
    finally:
        try:
            into.close()
        except OSError:
            pass


def playlist(source):
    """The pieces an HLS stream currently offers: [{url, length, time, init}]. time is when the piece was
    broadcast (None if the stream does not say), which is what lines the subtitles up with the picture."""
    if not source["hls"]:
        return []
    r = requests.get(source["url"], headers=source["http"], timeout=10)
    r.raise_for_status()
    pieces, when, length, init = [], None, None, None
    for line in r.text.splitlines():
        line = line.strip()
        if line.startswith("#EXT-X-PROGRAM-DATE-TIME:"):
            when = datetime.fromisoformat(line.split(":", 1)[1].replace("Z", "+00:00")).timestamp()
        elif line.startswith("#EXTINF:"):
            length = float(line[8:].split(",")[0])
        elif line.startswith("#EXT-X-MAP:"):
            found = re.search(r'URI="([^"]+)"', line)
            init = found and urljoin(r.url, found.group(1))
        elif line and not line.startswith("#") and length is not None:
            pieces.append({"url": urljoin(r.url, line), "length": length, "time": when, "init": init})
            when, length = (when + length if when else None), None
    return pieces


def _quick_sound(info):
    """The sound of an archive in pieces (HLS) where the site offers it: YouTube hands out the single-file
    version hardly faster than it plays, the pieces many times faster."""
    pieced = [f for f in info.get("formats") or []
              if f.get("url") and f.get("acodec") != "none" and "m3u8" in (f.get("protocol") or "")]
    only_sound = [f for f in pieced if f.get("vcodec") == "none"]
    if only_sound:
        return only_sound[-1]
    return min(pieced, key=lambda f: f.get("height") or 0) if pieced else info


def resolve(url):
    """-> {sound, pictures, title, video (YouTube id or ""), twitch (channel or ""), archive, duration}."""
    import yt_dlp
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noplaylist": True, "format": "bestaudio/worst"}) as ydl:
        info = ydl.extract_info(url, download=False)
    video = info.get("id", "") if info.get("extractor_key") == "Youtube" else ""
    twitch = info.get("display_id") or "" if info.get("extractor_key") == "TwitchStream" else ""
    duration = float(info.get("duration") or 0)
    if info.get("live_status") == "is_upcoming":
        raise RuntimeError("這個直播還沒開始。")
    # not every site says that a stream is live: with no length either, it is treated as one
    archive = not info.get("is_live") and bool(duration or video)
    if archive and not video:  # watching along needs the site's own player
        raise RuntimeError("只有 YouTube 的直播存檔可以在這裡看。其他網站請用「影片」模式新增。")
    if archive and not duration:
        raise RuntimeError("這個直播剛結束，YouTube 還在整理存檔，晚一點再試。")
    sound, pictures = _source(info), _pictures(info)
    if archive:  # a file, read from wherever the viewer is: none of the live-stream handling applies
        sound = _source(_quick_sound(info))
        pieced = [f for f in info.get("formats") or [] if "m3u8" in (f.get("protocol") or "")]
        pictures = _pictures({"formats": pieced}) or pictures
        for source in (sound, *pictures.values()):
            source["hls"] = False
            if source.get("pieces"):
                # A stream that has only just ended: YouTube still hands it out as thousands of little files of
                # equal length, each playable by itself. Their address alone gives just the first one.
                each = duration / len(source["pieces"])
                source["each"] = round(each) if round(each) and abs(each - round(each)) < 0.05 else each
    for picture in pictures.values():
        if picture["separate"]:
            picture["sound"] = sound
    return {"sound": sound, "pictures": pictures, "title": info.get("title") or url, "video": video, "twitch": twitch,
            "archive": archive, "duration": duration}


def _stamp(lines, of):
    """A short mark that changes whenever anything about these lines does."""
    seen = hash((of, tuple((x["id"], x.get("text"), x.get("zh"), x.get("pending"), x.get("waiting"), x.get("skipped"),
                            x.get("quota"), x.get("checked"), x.get("when"), id(x.get("words"))) for x in lines)))
    return f"{len(lines)}-{seen & 0xffffffffffff:x}"


class Session:
    def __init__(self, url, lang, target, engine="local"):
        self.url, self.target, self.engine = url, target, engine
        self.warning = ""          # something the viewer should be told, such as Gemini running out
        self.sound = {}            # line id -> its sound, until translated: Gemini may be chosen at any moment
        self.switched = False      # the viewer has just chosen the other engine
        self.notice = ""           # a passing state worth showing, such as waiting out a per-minute limit
        self.spent_until = 0.0     # Gemini said today's quota is gone: not worth asking before this
        self.missed = collections.deque()  # lines left without translation, to be done locally after all
        self.redo = collections.deque()    # (line, entries): a new word whose translation the line does not show yet
        self.log = []                      # every line, also those no longer kept for the screen: for the record
        self.record, self.started = None, time.time()
        self.record_lock = threading.Lock()
        self.retuned = False       # archive: the language changed, so what was heard has to be heard again
        self.lang = None if lang in (None, "", "auto") else lang
        self.state, self.message, self.title, self.video = "starting", "連接直播中…", "", ""
        self.twitch = ""           # the channel name of a Twitch stream: for its chat
        self.lines, self.next_id = [], 0
        self.lines_lock = threading.Lock()
        self.stopping = threading.Event()
        self.seen = time.time()
        self.ffmpeg = None
        self.listening = "收聽中…"
        self.audio = bytearray()   # not yet recognized, 16-bit mono
        self.head = None           # broadcast time of the first sample in it, if the stream says
        self.pictures = {}         # height -> source with picture, for the app's own player and screenshots
        self.translator = None
        self.timed = False         # the stream carries broadcast times
        self.relay = None          # ffmpeg feeding the app's own player
        self.relay_info = {"token": "", "base": None}
        self.frames = {}           # id -> captured picture
        self.folder = None
        self.audio_lock = threading.Lock()
        self.waits = collections.deque(maxlen=40)     # clock minus broadcast time of a sentence when its translation came
        self.ended = False         # no more sound is coming
        self.archive, self.duration = False, 0.0
        self.position = 0.0        # archive: where the viewer is
        self.heard = []            # archive: [from, to] already turned into subtitles
        self.times = {}            # captured picture id -> its place in the video
        self.todo = queue.Queue()  # lines waiting for translation

    # ------------------------------------------------------------ control
    def stop(self):
        self.stopping.set()
        if self.ffmpeg and self.ffmpeg.poll() is None:
            self.ffmpeg.kill()
        self.stop_relay()

    def switch(self, engine):
        """The other translation engine, from the next lines on, without stopping."""
        if engine == "gemini" and not S.get("gemini_key"):
            raise RuntimeError("要用 Gemini，請先在設定貼上 API key。")
        if engine == "local" and not self.translator and self.state == "live":
            self.translator = self._load_translator(True)  # says what is missing, and the engine stays as it was
        if engine == "gemini":
            G.reset()
        self.waits.clear()  # the other engine takes its own time
        self.engine, self.warning, self.notice, self.spent_until, self.switched = engine, "", "", 0.0, True
        if engine == "local":
            self._refill()

    def retune(self, lang, target):
        """Other languages, from the next sentence on (an archive is heard again from where the viewer is)."""
        lang = None if lang in (None, "", "auto") else lang
        if (lang, target) == (self.lang, self.target):
            return
        self.lang, self.target = lang, target
        self.retuned = self.archive

    def _refill(self, queued=False):
        """Lines Gemini has not translated get the local model's translation after all.
        queued: also those still in line for Gemini, which stays chosen."""
        with self.lines_lock:
            for x in self.lines:
                if not x["zh"] and (queued or not x["pending"] or x.get("waiting")) and not x.get("shot"):
                    x.update(pending=True, quota=False, skipped=False, waiting=False, counted=True)  # late for another reason
                    self.missed.append(x)

    def reword(self, entries):
        """The word list has changed: new readings at once, and new translations where a word asks for one."""
        with self.lines_lock:
            for x in self.log:
                P.reread([x], entries)
            if self.target == "zh":
                self.redo.extend((x, entries) for x in self.lines if x["zh"] and not x.get("shot")
                                 and words.unmet(entries, x["text"], x["zh"], P.to_trad))

    def save_record(self):
        with self.record_lock:
            with self.lines_lock:
                lines = [dict(x) for x in self.log]
            if not lines:
                return
            stamp = _stamp(lines, self.title)
            if self.record and stamp == getattr(self, "saved", None):  # nothing new since it was last written
                return
            try:
                self.record = self.record or records.new(self.title, self.started)
                records.write(self.record, self.title, self.url, self.started, lines, self.archive)
                self.saved = stamp
            except OSError:  # a full or missing disk must not end the stream
                traceback.print_exc()

    def _keep_record(self):
        while not self.stopping.wait(10):
            self.save_record()

    def _forget_frames(self):
        folder, self.folder = self.folder, None
        self.frames = {}
        if folder:
            try:
                folder.cleanup()
            except OSError:  # a picture is still being sent: Windows cleans the temporary folder later
                pass

    def stop_relay(self):
        if self.relay and self.relay.poll() is None:
            self.relay.kill()

    def snapshot(self, at=None, seen=""):
        """seen: the stamp of the lines the page already has. They are left out ("lines": None) if nothing about them
        has changed: the page asks again every fraction of a second, and there may be hundreds."""
        self.seen = time.time()
        if at is not None and self.archive:
            self.position = max(0.0, min(at, self.duration))
        with self.lines_lock:
            lines = [dict(x) for x in self.lines]
        if self.archive:  # hours of subtitles would be too much to send every time: those around the viewer
            lines = sorted((x for x in lines if self.position - 600 <= (x["when"] or 0) <= self.position + AHEAD + 60),
                           key=lambda x: x["when"] or 0)
        stamp = _stamp(lines, self.started)
        return {"state": self.state, "message": self.message, "title": self.title, "video": self.video, "twitch": self.twitch,
                "target": self.target, "stamp": stamp, "lines": None if stamp == seen else lines, "now": time.time(), "timed": self.timed,
                "picture": bool(self.pictures), "heights": sorted(self.pictures, reverse=True), "relay": dict(self.relay_info), "engine": self.engine, "warning": self.warning,
                "notice": self.notice, "lang": self.lang or "auto", "need": self.sync_need(),
                "archive": self.archive, "duration": self.duration, "heard": [list(x) for x in self.heard]}

    # ------------------------------------------------------------ work (the caller already holds the GPU)
    def run(self):
        model = translator = None
        try:
            found = resolve(self.url)
            self.title, self.video, self.pictures = found["title"], found["video"], found["pictures"]
            self.twitch = found["twitch"]
            self.archive, self.duration = found["archive"], found["duration"]
            self.message = "載入語音辨識模型…"
            model, device = P._load_whisper(live=True)
            if device == "CPU":
                self.listening = "收聽中（沒有可用的 NVIDIA 顯示卡，用 CPU 辨識）"
            # with Gemini translating, the local model is only a spare: it takes no graphics memory until it is needed
            if self.engine != "gemini" or S.get("local_translate"):
                self.message = "準備翻譯模型…"
                try:
                    translator = self.translator = self._load_translator()
                except Exception:  # noqa: BLE001
                    if self.engine != "gemini":
                        raise
                    traceback.print_exc()
            if self.stopping.is_set():
                return
            translating = threading.Thread(target=self._translate, args=(translator,), daemon=True)
            translating.start()
            threading.Thread(target=self._keep_record, daemon=True).start()
            if self.archive:
                self.state = "live"
                self._follow(model, found["sound"])
            else:
                threading.Thread(target=self._listen, args=(found["sound"],), daemon=True).start()
                self.state, self.message = "live", self.listening
                self._recognize(model)
            self.todo.put(None)
            self._wait_for(translating)
            if not self.stopping.is_set():
                self.state, self.message = "ended", "直播已結束或中斷。"
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            if not self.stopping.is_set():  # stopped in the middle of a download is not a fault
                self.state, self.message = "error", f"錯誤：{P.explain(e)}"
        finally:
            # why a session ended is otherwise impossible to tell afterwards (ASCII only: any console can print it)
            why = "stopped" if self.stopping.is_set() else "error" if self.state == "error" else "the sound ended"
            print(f"[live] session over ({why}) after {self.next_id} lines", flush=True)
            self.stop()
            self.save_record()
            self._forget_frames()
            if self.state in ("starting", "live"):
                self.state, self.message = "ended", "已停止。"
            del model
            gc.collect()
            self._unload_translator()
            P._gpu.release()

    def _load_translator(self, wanted=False):
        """wanted: the local model is about to be used, so it is worth downloading (not for a spare beside Gemini)."""
        name = P.pick_model(spare=500)  # recognition stays loaded beside it for as long as the stream runs
        other = [] if P.OLLAMA_MODEL else [m for m in (P.MODEL_BIG, P.MODEL_SMALL) if m != name]
        # the other size will do: slower or rougher beats a long download
        found = next((m for m in [name] + other if m in P.find_model(m)), None)
        if found:
            name = found
        elif P.unseen_model(name):
            raise RuntimeError(P.unseen_model(name))
        elif wanted or self.engine != "gemini" or S.get("local_translate"):
            self._download(name)
        else:
            raise RuntimeError(f"翻譯模型 {name} 還沒下載。")
        requests.post(f"{P.OLLAMA_URL}/api/generate", json={"model": name, "keep_alive": "10m"}, timeout=120)
        return name

    def _unload_translator(self):
        """The stream is over: give the graphics memory back now, not minutes later (a game may be waiting for it)."""
        if self.translator:
            try:
                requests.post(f"{P.OLLAMA_URL}/api/generate", json={"model": self.translator, "keep_alive": 0}, timeout=10)
            except requests.RequestException:
                pass

    def _download(self, name):
        """First use on this computer: fetch the translation model, saying how far it has got."""
        before = self.message

        def progress(done):
            if self.stopping.is_set():
                raise RuntimeError("已停止。")
            self.message = f"下載翻譯模型 {name}… {done:.0%}"

        self.message = f"下載翻譯模型 {name}…"
        P.download_model(name, progress)
        self.message = before

    def _listen(self, source):
        """Keep the sound coming: connections to a stream drop now and then, so reconnect while it is still on."""
        failures = 0
        try:
            while not self.stopping.is_set():
                started = time.time()
                self._pull(source)
                if self.stopping.is_set():
                    break
                failures = 0 if time.time() - started > 60 else failures + 1
                if failures > RETRIES:
                    break
                self.message = "重新連接中…"
                self.stopping.wait(2)
                try:
                    found = resolve(self.url)
                    if found["archive"]:  # it has ended: do not start over from the beginning of the recording
                        break
                    source, self.pictures = found["sound"], found["pictures"]
                except Exception as e:  # noqa: BLE001  the stream is over, or the network is gone
                    print("[live] cannot reconnect:", e)
                    break
        finally:
            self.ended = True

    def _pull(self, source):
        head = None
        try:
            pieces = playlist(source)
            head = pieces[-1]["time"] if pieces else None  # ffmpeg is told to start at this piece
        except Exception as e:  # noqa: BLE001  without broadcast times the subtitles still work, only unsynchronized
            print("[live] no broadcast times:", type(e).__name__)
        with self.audio_lock:
            self.audio.clear()
            self.head = head
        self.timed = head is not None
        cmd = [P.ffmpeg_exe(), "-nostdin", "-loglevel", "error", *_input(source), "-vn", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "pipe:1"]
        started, received = time.time(), 0
        with tempfile.TemporaryFile() as errors:
            self.ffmpeg = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errors)
            if self.stopping.is_set():  # stopped while it was being launched
                self.ffmpeg.kill()
            while True:
                block = self.ffmpeg.stdout.read(RATE)  # half a second
                if not block:
                    break
                if not received and self.state == "live":
                    self.message = self.listening
                received += len(block)
                with self.audio_lock:
                    self.audio += block
                    self._cut_front(len(self.audio) - RATE * 2 * 60)  # if we ever fall a minute behind, drop the oldest sound
            self.ffmpeg.wait()
            if not self.stopping.is_set():
                errors.seek(0)
                why = re.sub(r"https?://\S+", "<url>", errors.read()[-600:].decode("utf-8", "replace")).strip()
                print(f"[live] sound stopped after {time.time() - started:.0f}s ({received / RATE / 2:.0f}s received, "
                      f"exit {self.ffmpeg.returncode}) {why}", flush=True)

    def _recognize(self, model):
        import numpy as np
        from faster_whisper.vad import VadOptions, get_speech_timestamps
        vad = VadOptions(min_silence_duration_ms=300, speech_pad_ms=150)
        while not self.stopping.is_set():
            if time.time() - self.seen > IDLE_STOP:
                print("[live] nobody is watching any more: stopping", flush=True)
                self.stop()
                break
            time.sleep(0.25)
            with self.audio_lock:
                raw = bytes(self.audio[:int(RATE * (MAX_PIECE + 1)) * 2])
                head = self.head
                behind = len(self.audio) / 2 / RATE
            raw = raw[:len(raw) // 2 * 2]
            length = len(raw) // 2
            if length < RATE and not self.ended:
                continue
            if length == 0:
                break
            audio = np.frombuffer(raw, np.int16).astype("float32") / 32768
            speech = get_speech_timestamps(audio, vad)
            if not speech:
                self._drop(length if self.ended else max(0, length - RATE // 2))
                continue
            cut = self._cut_point(np, audio, speech, behind)
            if cut is None:
                continue
            self._drop(cut)
            self._piece(model, audio[:cut], behind - cut / RATE, head and head + speech[0]["start"] / RATE)

    # ------------------------------------------------------------ archives: stay a little ahead of the viewer
    def _wanted(self):
        """Where to listen from now, or None while there is enough ahead of the viewer."""
        if self.retuned:
            self.retuned = False
            self.save_record()  # what was heard in the old languages keeps its own record
            with self.record_lock, self.lines_lock:
                self.record, self.started = None, time.time()
                self.log.clear()
                self.redo.clear()
                self.lines.clear()
            self.heard.clear()
            self.missed.clear()
        at = self.position
        for start, end in self.heard:
            if start - 1 <= at <= end + 5:
                return end if end < self.duration - 0.5 and end - at < RESUME else None
        return max(0.0, at - 1) if at < self.duration - 0.5 else None

    def _follow(self, model, sound):
        failures = 0
        while not self.stopping.is_set():
            if time.time() - self.seen > IDLE_STOP:
                print("[live] nobody is watching any more: stopping", flush=True)
                self.stop()
                break
            start = self._wanted()
            if start is None:
                self.message = "字幕已準備好"
                self.stopping.wait(0.3)
                continue
            self.message = "辨識中…"
            if self._stretch(model, sound, start):
                failures = 0
                continue
            failures += 1
            if failures > RETRIES:
                raise RuntimeError("讀不到這個存檔的聲音。")
            self.stopping.wait(2)
            try:  # the address of the sound runs out after some hours
                found = resolve(self.url)
                sound, self.pictures = found["sound"], found["pictures"]
            except Exception as e:  # noqa: BLE001
                print("[live] cannot reconnect:", type(e).__name__)

    def _stretch(self, model, sound, start):
        """Listen on from `start` until far enough ahead, or the viewer jumps elsewhere. False: reading failed."""
        import numpy as np
        from faster_whisper.vad import VadOptions, get_speech_timestamps
        vad = VadOptions(min_silence_duration_ms=300, speech_pad_ms=150)
        span = next((x for x in self.heard if abs(x[1] - start) < 0.01), None)
        again = ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5"]
        output = ["-vn", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "pipe:1"]
        done = threading.Event()
        if sound.get("pieces"):
            first, into = _piece_at(sound, start)
            cmd = [P.ffmpeg_exe(), "-loglevel", "error", "-i", "pipe:0", "-ss", f"{into:.2f}", *output]
            reader = self.ffmpeg = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            threading.Thread(target=_feed, args=(sound, first, reader.stdin, done), daemon=True).start()
        else:
            cmd = [P.ffmpeg_exe(), "-nostdin", "-loglevel", "error", *again, "-ss", f"{start:.2f}", *_input(sound), *output]
            reader = self.ffmpeg = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        buffer, head, self.ended = bytearray(), start, False
        full = int(RATE * (MAX_PIECE + 1)) * 2
        try:
            while not self.stopping.is_set():
                while not self.ended and len(buffer) < full:
                    block = reader.stdout.read(RATE)
                    self.ended = not block
                    buffer += block
                raw = bytes(buffer[:full // 2 * 2])
                raw = raw[:len(raw) // 2 * 2]
                length = len(raw) // 2
                if not length:  # the end of the sound: of the video, or a broken connection
                    if head >= self.duration - END:  # the sound is often a little shorter than the length given
                        if span:
                            span[1] = self.duration
                        else:
                            self.heard.append([start, self.duration])
                        return True
                    return head > start + 1
                audio = np.frombuffer(raw, np.int16).astype("float32") / 32768
                speech = get_speech_timestamps(audio, vad)
                if speech:
                    cut = self._cut_point(np, audio, speech, len(buffer) / 2 / RATE) or length
                else:
                    cut = length if self.ended else max(1, length - RATE // 2)
                piece_at = head
                del buffer[:cut * 2]
                head += cut / RATE
                if speech:
                    self._piece(model, audio[:cut], 0, max(0.01, piece_at + speech[0]["start"] / RATE))
                if span is None:
                    span = [start, head]
                    self.heard.append(span)
                else:
                    span[1] = head
                following = next((x for x in self.heard if x is not span and x[0] - 0.01 <= head <= x[1]), None)
                if following:  # ran into a part heard earlier
                    span[0], span[1] = min(span[0], following[0]), following[1]
                    self.heard.remove(following)
                    return True
                at = self.position
                if self.retuned or at < span[0] - 1 or at > span[1] + 5 or span[1] - at > AHEAD:
                    return True
            return True
        finally:
            done.set()
            if reader.poll() is None:
                reader.kill()

    def _cut_point(self, np, audio, speech, behind):
        """Sample to cut at, or None to keep listening."""
        length, last = len(audio), speech[-1]["end"]
        if self.ended or length - last >= PAUSE * RATE:
            return length if self.ended else min(length, last + RATE // 5)
        if length < MAX_PIECE * RATE:
            return None
        if len(speech) > 1:  # cut in the latest gap
            return (speech[-2]["end"] + speech[-1]["start"]) // 2
        step, start = RATE // 10, length - int(2.5 * RATE)  # nobody pauses: cut at the quietest moment
        quiet = min(range(start, length - step, step), key=lambda i: float(np.abs(audio[i:i + step]).mean()))
        return quiet + step // 2

    def _drop(self, samples):
        with self.audio_lock:
            self._cut_front(samples * 2)

    def _cut_front(self, size):
        """Forget the oldest bytes of sound (the caller holds audio_lock)."""
        if size <= 0:
            return
        size = min(size, len(self.audio))
        del self.audio[:size]
        if self.head:
            self.head += size / 2 / RATE

    def _piece(self, model, audio, waiting, when):
        hints = words.hotwords()

        def hear(language, hints=hints):
            found, info = model.transcribe(audio, language=language, vad_filter=True, condition_on_previous_text=False,
                                           beam_size=3, without_timestamps=True, hotwords=hints)
            return list(found), info

        segments, info = hear(self.lang)
        if not self.lang and info.language not in ("ja", "en"):  # a short noise is easily taken for some other language
            japanese = sum(x["lang"] == "ja" for x in self.lines[-20:] if "lang" in x)
            english = sum(x["lang"] == "en" for x in self.lines[-20:] if "lang" in x)
            segments, info = hear("en" if english > japanese else "ja")
        joiner = "" if info.language == "ja" else " "

        def said(found):
            return joiner.join(s.text.strip() for s in found if not P._CREDITS.match(s.text.strip())).strip()

        text = said(segments)
        if hints:
            text = P.honest(text, lambda: said(hear(info.language, None)[0]))
        if not text or text == hints or P._MADE_UP.match(text) or not re.search(r"\w", text) or text.lower().strip(" .!") == "you":
            return
        line = {"text": text, "zh": "", "lang": info.language, "at": time.time(),
                "length": round(len(audio) / RATE, 1), "behind": round(max(waiting, 0), 1), "pending": True, "when": when}
        if info.language == "ja":
            line["words"] = P.readings(text)
        self._add(line)
        self.sound[line["id"]] = (audio * 32767).astype("int16").tobytes()
        self.todo.put(line)

    def _add(self, line):
        with self.lines_lock:
            line["id"] = self.next_id
            self.next_id += 1
            self.lines.append(line)
            self.log.append(line)
            del self.lines[:-(KEEP_ARCHIVE if self.archive else KEEP_LINES)]

    def _translate(self, model):
        """With Gemini chosen, Gemini listens again, corrects the original and translates it. With the "local
        translation" switch it only provides the original: each line is translated here at once, and once more if Gemini
        heard something else."""
        better = queue.Queue()
        refining = threading.Thread(target=self._refine, args=(better,), daemon=True)
        refining.start()
        while not self.stopping.is_set():
            try:
                line = self.todo.get(block=not (self.missed or self.redo), timeout=0.5)
            except queue.Empty:
                if self.missed:  # nothing new to do: catch up, the latest first
                    self._by_local(model, self.missed.pop())
                elif self.redo:
                    self._again(model, *self.redo.pop())
                continue
            if line is None:
                break
            if (self.archive and not line.get("later") and not self.todo.empty()
                    and not self.position - 30 <= line["when"] <= self.position + AHEAD + 30):
                line["later"] = True  # the viewer has jumped elsewhere: what is on screen there comes first
                self.todo.put(line)
                continue
            if self.engine != "gemini":
                self.sound.pop(line["id"], None)
                self._by_local(model, line)
                continue
            if self._own_zh():
                self._by_local(model, line)
            better.put(line)
        better.put(None)
        self._wait_for(refining)

    def _wait_for(self, thread, seconds=60):
        """Let the last lines be translated; but after "stop" nobody waits, so the next session can start at once
        (a request still under way ends on its own)."""
        until = time.time() + seconds
        while thread.is_alive() and not self.stopping.is_set() and time.time() < until:
            thread.join(0.2)
        thread.join(2)

    def _own_zh(self):
        """With Gemini: translate on this computer? (The "local translation" switch.)"""
        return bool(S.get("local_translate") and self._spare())

    def _refine(self, todo):
        asked, failures, gap = 0.0, 0, GEMINI_EVERY
        held = []  # lines waiting out a per-minute limit: asked again together with what has come since
        last = False
        while not self.stopping.is_set() and not last:
            self._give_up_if_allowed()
            try:
                line = todo.get(timeout=0.5)
                last = line is None
            except queue.Empty:
                if not held:
                    continue
                line = None
            batch, held = held + ([line] if line else []), []
            if not batch:
                continue
            if self.switched:  # a fresh start: no waiting left over from before
                self.switched, asked, failures, gap = False, 0.0, 0, GEMINI_EVERY
            spent = self.engine == "gemini" and time.time() < self.spent_until
            # when there is something to read already, ask less often: each request then carries more lines
            while (not spent and not last and self.engine == "gemini" and not self.switched and not self.stopping.is_set()
                   and time.time() - asked < (max(gap, GEMINI_EVERY_DRAFTED) if not any(x["pending"] for x in batch) else gap)):
                self.stopping.wait(0.2)
            while not last and len(batch) < GEMINI_BATCH and not todo.empty():
                more = todo.get()
                if more is None:
                    last = True
                else:
                    batch.append(more)
            if self.stopping.is_set():
                return
            if spent:  # today's quota is gone and the viewer wants no local translation: say so at once
                self._without(batch)
            elif self.engine == "gemini":
                asked = time.time()
                try:
                    self._by_gemini(batch)
                    failures, gap, self.warning, self.notice = 0, GEMINI_EVERY, "", ""
                except G.GeminiQuota as e:
                    print(f"[live] Gemini limit reached ({'today' if e.daily else f'{e.wait:.0f}s'})", flush=True)
                    if self.engine != "gemini":  # the viewer has already moved to the local model
                        pass
                    elif not e.daily and not last:  # passes by itself: keep these lines and ask again
                        held, gap = batch, max(e.wait, GEMINI_EVERY)
                        self.notice = "Gemini 暫時到達每分鐘上限，稍後自動繼續。"
                        with self.lines_lock:
                            for x in held:
                                x["waiting"] = True
                        continue
                    elif e.daily:
                        self.spent_until, self.notice = time.time() + e.wait, ""
                        self._give_up_if_allowed()
                        if self.engine == "gemini":  # stay with Gemini, as the user chose
                            self._without(batch)
                except Exception as e:  # noqa: BLE001  network trouble or a refused request
                    print("[live] Gemini failed:", type(e).__name__, flush=True)
                    failures += 1
                    if self.engine == "gemini" and (failures >= 3 or "API key" in str(e)):
                        self._leave_gemini("Gemini 無法使用，直播改用本機翻譯。請到設定檢查 API key。")
            for x in batch:
                self.sound.pop(x["id"], None)
                if x["pending"] and not self.stopping.is_set():  # Gemini did not answer for this one, and there was no draft
                    self._by_local(None, x)

    def _without(self, batch):
        """These lines stay as the original only."""
        with self.lines_lock:
            for x in batch:
                if not x["zh"]:
                    x.update(pending=False, quota=True, waiting=False, shown=time.time())
                else:
                    x["pending"] = False

    def _give_up_if_allowed(self):
        """While today's quota is gone: leave Gemini if the switch says so (it may be turned on later), else say
        what the viewer gets meanwhile."""
        if self.engine != "gemini" or time.time() >= self.spent_until:
            return
        if S.get("auto_local"):
            self._leave_gemini("Gemini 今天的額度用完了，直播已改用本機翻譯。")
        elif S.get("local_translate"):
            self.warning = "Gemini 今天的額度用完了，原文暫時用本機辨識，翻譯照常。"
        else:
            self.warning = "Gemini 今天的額度用完了。開啟「本機翻譯」或「用完改本機」就能繼續翻譯。"

    def _leave_gemini(self, why):
        self.engine, self.warning, self.notice = "local", why, ""
        self._refill()

    def _spare(self):
        """The local translation model, loaded now if it could not be at the start."""
        if not self.translator:
            try:
                self.translator = self._load_translator()
            except Exception:  # noqa: BLE001
                traceback.print_exc()
        return self.translator

    def _by_local(self, model, line):
        text, zh = line["text"], ""
        if not self.archive and self.todo.qsize() > BACKLOG and not (self.target == "en" and line["lang"] == "en"):
            line["skipped"] = True
        else:
            zh = self._local_zh(model, text, line["lang"])
        with self.lines_lock:
            if line.get("checked"):  # Gemini has answered meanwhile: its line stands
                line["pending"] = False
                return
            line.update(zh=zh, pending=False, shown=time.time())
        self._arrived(line)

    def _again(self, model, line, entries):
        """Translate a line anew for a new word; the old translation stays unless the new one really uses it."""
        text = line["text"]
        zh = self._local_zh(model, text, line["lang"])
        if zh and not words.unmet(entries, text, zh, P.to_trad):
            with self.lines_lock:
                if line["text"] == text:
                    line["zh"] = zh

    def _local_zh(self, model, text, lang):
        """This computer's translation of one sentence, "" if there is none to be had."""
        if self.target == "en" and lang == "en":
            return text
        try:
            model = model or self._spare()
            zh = textfx.laugh(text, self.target)
            if not zh and model:
                name = {"ja": "Japanese", "en": "English"}.get(lang, "the source language")
                zh = P._translate_one(model, name, text, self.target) or ""
            return P.finish(text, zh, self.target) if zh else ""
        except Exception:  # noqa: BLE001  one bad line must not end the session
            traceback.print_exc()
            return ""

    def _by_gemini(self, batch):
        pcm, drafts, at = bytearray(), [], 0.0
        for x in batch:
            data = self.sound.get(x["id"], b"")
            length = len(data) / 2 / RATE
            drafts.append({"id": x["id"], "start": round(at, 1), "end": round(at + length, 1), "draft": x["text"]})
            pcm += data + bytes(RATE)  # half a second of silence between sentences
            at += length + 0.5
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(bytes(pcm))
        own = self._own_zh()
        job = {"title": self.title, "target": self.target, "lang": batch[-1]["lang"], "hear_only": own}
        got = G.live_lines(job, out.getvalue(), drafts)
        for x in batch:
            src, zh = got.get(x["id"], ("", ""))
            if not (src if own else zh):
                continue
            ruby = P.readings(src) if x["lang"] == "ja" else None
            if not own:
                zh = P.finish(src, zh, self.target)
            elif src == x["text"] and x["zh"]:  # recognition had it right: so has the translation
                zh = x["zh"]
            else:
                zh = self._local_zh(None, src, x["lang"])
            with self.lines_lock:
                x.update(text=src, zh=zh or x["zh"], pending=False, skipped=False, checked=True, shown=time.time())
                if ruby:
                    x["words"] = ruby
            self._arrived(x)


    # ------------------------------------------------------------ the app's own player (synchronized picture)
    def _arrived(self, line):
        """A line has its (first) translation: note how long after being said that was."""
        if line["zh"] and line.get("when") and not self.archive and not line.get("counted") and not line.get("waiting"):
            line["counted"] = True
            self.waits.append(time.time() - line["when"])

    def sync_start(self):
        return SYNC_START_GEMINI if self.engine == "gemini" and not S.get("local_translate") else SYNC_START

    def sync_need(self):
        """Seconds behind the broadcast the picture has to be for nearly every translation to be there in time, or
        None while too little has been heard to tell."""
        if len(self.waits) < 8:
            return None
        late = sorted(self.waits)
        return round(min(SYNC_MAX, max(SYNC_MIN, late[int(0.95 * (len(late) - 1))] + 1.5)), 1)

    def play(self, token, synced, height=0):
        """The stream as fragmented MP4 for a <video> element, played at normal speed from a few pieces back."""
        source = _choose(self.pictures, height or 720)
        if not source:
            raise RuntimeError("這個直播沒有可以直接播放的畫面。")
        back, base, burst = 1, None, 3.0
        pieces = playlist(source)
        if pieces:
            wanted = (self.sync_need() or self.sync_start()) if synced else NOW_BACK
            total = 0.0
            for back, piece in enumerate(reversed(pieces), 1):
                total += piece["length"]
                # synchronized: counted from the clock, as what has to be waited for is; else from the newest picture
                behind = time.time() + 1 - piece["time"] if synced and piece["time"] else total
                if behind >= wanted:
                    break
            base = pieces[-back]["time"]
            # Hand the player a reserve at once, out of what is already there: without one, any piece that arrives
            # late (large ones, at high quality) stops the picture. Where it starts, and so how far behind it is, stays.
            burst = max(3.0, min(total - 2, RESERVE))
        self.stop_relay()
        paced = ["-readrate", "1", "-readrate_initial_burst", f"{burst:g}", "-readrate_catchup", "4"]  # refill after a hiccup
        inputs, maps = [*paced, *_input(source, back)], []
        if source["separate"]:  # -isync keeps the two in step even if one starts a piece later
            inputs += [*paced, "-isync", "0", *_input(source["sound"], back)]
            maps = ["-map", "0:v:0", "-map", "1:a:0"]
        cmd = [P.ffmpeg_exe(), "-nostdin", "-loglevel", "error", *inputs, *maps, "-c", "copy", "-bsf:a", "aac_adtstoasc", "-movflags", "frag_keyframe+empty_moov+default_base_moof",
               "-frag_duration", "500000", "-f", "mp4", "pipe:1"]
        relay = self.relay = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.relay_info = {"token": token, "base": base, "step": pieces[-1]["length"] if pieces else None}

        def chunks():
            try:
                while not self.stopping.is_set():
                    block = relay.stdout.read1(65536)
                    if not block:
                        break
                    yield block
            finally:
                if relay.poll() is None:
                    relay.kill()

        return chunks()

    # ------------------------------------------------------------ screenshots
    def grab(self, when, height=0):
        """Keep the full frame shown at broadcast time `when` (or the newest one) -> its id."""
        source = _choose(self.pictures, height or 1080)  # the sharper, the better the text is read
        if not source:
            raise RuntimeError("這個直播沒有可以擷取的畫面。")
        if not self.folder:
            self.folder = tempfile.TemporaryDirectory(prefix="ytt-live-")
        folder = Path(self.folder.name)
        name = f"{time.time_ns():x}"
        png, offset = folder / f"{name}.png", 0.0
        pieces = playlist(source)
        if self.archive and source.get("pieces"):
            number, offset = _piece_at(source, max(when or 0, 0))
            clip = folder / f"{name}.seg"
            clip.write_bytes(_fetch(source["pieces"][number], source["http"]))
            args = ["-i", str(clip), "-ss", f"{min(offset, source['each'] - 0.1):.2f}"]
        elif self.archive:
            clip, args = None, ["-ss", f"{max(when or 0, 0):.2f}", *_input(source)]
        elif pieces:
            piece = pieces[-1]
            if when and pieces[0]["time"]:
                piece = next((p for p in reversed(pieces) if p["time"] <= when), pieces[0])
                offset = min(max(when - piece["time"], 0.0), max(piece["length"] - 0.1, 0.0))
            data = b""
            for url in (piece["init"], piece["url"]):
                if url:
                    r = requests.get(url, headers=source["http"], timeout=20)
                    r.raise_for_status()
                    data += r.content
            clip = folder / f"{name}.seg"
            clip.write_bytes(data)
            args = ["-i", str(clip), "-ss", f"{offset:.2f}"]
        else:
            clip, args = None, _input(source)
        self.times[name] = when
        r = subprocess.run([P.ffmpeg_exe(), "-nostdin", "-y", "-loglevel", "error", *args, "-frames:v", "1", str(png)],
                           capture_output=True, timeout=40)
        if clip:
            clip.unlink(missing_ok=True)
        if r.returncode != 0 or not png.exists():
            raise RuntimeError("擷取畫面失敗，請再試一次。")
        return self._hold(name, png)

    def keep(self, picture):
        """Hold on to a picture taken some other way (of the chat), to be boxed like a captured frame -> its id."""
        if not self.folder:
            self.folder = tempfile.TemporaryDirectory(prefix="ytt-live-")
        name = f"{time.time_ns():x}"
        png = Path(self.folder.name) / f"{name}.png"
        picture.save(png)
        return self._hold(name, png)

    def _hold(self, name, png):
        self.frames[name] = png
        while len(self.frames) > FRAMES:
            self.frames.pop(next(iter(self.frames))).unlink(missing_ok=True)
        return name

    def read_box(self, frame, box):
        """Read and translate the boxed part of a captured frame; the result joins the subtitle list."""
        png = self.frames.get(frame)
        if not png or not png.exists():
            raise RuntimeError("這張畫面已經過期，請重新擷取。")
        x, y, w, h = (max(0.0, min(1.0, v)) for v in box)
        crop = png.with_name(f"{png.stem}-crop.png")
        vf = f"crop=iw*{w:.5f}:ih*{h:.5f}:iw*{x:.5f}:ih*{y:.5f}"
        r = subprocess.run([P.ffmpeg_exe(), "-nostdin", "-y", "-loglevel", "error", "-i", str(png), "-vf", vf, str(crop)],
                           capture_output=True, timeout=40)
        if r.returncode != 0 or not crop.exists():
            raise RuntimeError("框得太小了，請框大一點。")
        when = max(0.01, self.times.get(frame) or 0) if self.archive else None
        return self.read_picture(crop, when)

    def _read_words(self, one):
        """The local translation of words read from a picture, or ""."""
        name = "Japanese" if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", one) else "English"
        if self.target == "en" and name == "English":
            return one
        zh = textfx.laugh(one, self.target) or (self._spare() and P._translate_one(self.translator, name, one, self.target))
        return P.finish(one, zh, self.target) if zh else ""

    def read_picture(self, crop, when=None):
        """Read and translate the words in a picture (which is then removed); the result joins the subtitle list."""
        zh = ""
        try:
            use = (self.engine == "gemini" or S.get("ocr_engine") == "gemini") and S.get("gemini_key")
            if use:
                try:
                    text, zh = G.read_image({"title": self.title, "target": self.target}, crop)
                    zh = P.finish(text, zh, self.target)
                except G.GeminiQuota as e:
                    P.switch_to_local(None, e)
                    use = False
            if not use:
                text = C.ocr_local(crop)
                if not text:
                    raise RuntimeError("框起來的地方認不出文字，可以框大一點，或改用 Google Gemini。")
                try:
                    zh = self._read_words(" ".join(text.split()))
                    rows = [r.strip() for r in text.splitlines() if r.strip()]
                    if not zh and len(rows) > 1:  # several chat messages at once can be too much: one row at a time
                        done = [self._read_words(r) for r in rows]
                        zh = chr(10).join(d or r for d, r in zip(done, rows)) if any(done) else ""
                except Exception:  # noqa: BLE001  keep the recognized text even if translation fails
                    traceback.print_exc()
        finally:
            crop.unlink(missing_ok=True)
        line = C.annotate({"text": text, "zh": zh, "shot": True, "pending": False, "at": time.time(), "when": when, "length": 4})
        self._add(line)
        return line


def running():
    return bool(_session and _session.state in ("starting", "live"))


def switch(engine):
    if not running():
        raise RuntimeError("直播沒有在跟看中。")
    _session.switch(engine)


def reword(entries):
    if running():
        _session.reword(entries)


def close():
    """The viewer is done with this stream: stop it and clear the screen."""
    global _session
    with _lock:
        stop()
        _session = None


def fill():
    """"Local translation" has just been turned on."""
    if running():
        _session._refill(queued=True)


def retune(lang, target):
    if not running():
        raise RuntimeError("直播沒有在跟看中。")
    _session.retune(lang, target)


def shutdown():
    """The program is closing: end the session and take its temporary files along."""
    if _session:
        _session.stop()
        _session.save_record()
        _session._forget_frames()


def current():
    """The session that is running now (screenshots and the player need one)."""
    if not _session or _session.state != "live":
        raise RuntimeError("直播沒有在跟看中。")
    return _session


def start(url, lang, target, engine=""):
    global _session
    with _lock:
        if _session and _session.state in ("starting", "live"):
            raise P.Busy("已經有一個直播在跟看中，請先停止。")
        if not P._gpu.acquire(timeout=5):  # a session that was just stopped needs a moment to let go
            raise P.Busy("正在處理影片，等它跑完（或刪除）才能看直播。")
        if engine not in ("local", "gemini"):
            engine = "gemini" if S.use_gemini() else "local"
        elif engine == "gemini" and not S.get("gemini_key"):
            engine = "local"
        G.reset()
        _session = Session(url, lang, target, engine)
        threading.Thread(target=_session.run, daemon=True).start()


def stop():
    if _session and _session.state in ("starting", "live"):
        print("[live] stop requested from the page", flush=True)
        _session.stop()


def status(at=None, seen=""):
    if not _session:
        return {"state": "idle", "message": "", "title": "", "video": "", "lines": [], "now": time.time(),
                "timed": False, "picture": False, "heights": [], "relay": {"token": "", "base": None}, "engine": "", "warning": "",
                "archive": False, "duration": 0, "heard": []}
    return _session.snapshot(at, seen)


def stop_relay():
    if _session:
        _session.stop_relay()
