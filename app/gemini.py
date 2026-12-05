"""Gemini step: listen to the audio, correct Whisper's text line by line, and translate.

Whisper keeps the timestamps (accurate seeking); Gemini only rewrites the text of each line,
so subtitles stay aligned while recognition quality goes up.
"""
import base64
import json
import re
import subprocess
import time
from pathlib import Path

import requests

import settings as S
import textfx
import words

API = "https://generativelanguage.googleapis.com/v1beta"
CHUNK_SEC = 300  # audio sent per request
MAX_LINE_SEC = 7  # lines longer than this should be split

SCHEMA = {
    "type": "OBJECT",
    "properties": {"t": {"type": "ARRAY", "items": {
        "type": "OBJECT",
        "properties": {"id": {"type": "INTEGER"}, "start": {"type": "NUMBER"}, "end": {"type": "NUMBER"},
                       "src": {"type": "STRING"}, "zh": {"type": "STRING"}},
        "required": ["id", "start", "end", "src", "zh"]}}},
    "required": ["t"],
}

_model_cache = {}
_fallbacks = {}
_exhausted = {}  # model -> (when it is worth asking again, whether it is the whole day's quota that is gone)
DAY_RETRY = 120  # a model out of its daily quota is still tried now and then (billing may have been turned on)


class GeminiError(RuntimeError):
    pass


class GeminiQuota(GeminiError):
    """No model can be used right now. daily: today's free quota is gone; else a limit that passes in `wait` seconds."""

    def __init__(self, message, daily=False, wait=60.0):
        super().__init__(message)
        self.daily, self.wait = daily, wait


def _limit(r):
    """What a "429" says -> (is it the day's quota, seconds before asking is worth it)."""
    if "PerDay" in r.text:
        return True, DAY_RETRY
    found = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', r.text)
    return False, min(max(float(found.group(1)) + 1, 5), 600) if found else 60.0


def reset():
    """The user asked for Gemini again (new key, pressed a button): forget who was out, and simply ask."""
    _exhausted.clear()


def _cooling(model):
    """(seconds until this model may be asked again, daily); (0, False) if it may now."""
    until, daily = _exhausted.get(model, (0, False))
    left = until - time.time()
    return (left, daily) if left > 0 else (0, False)


def _spent(models):
    """The error for "none of them will answer": only if every one is out for the day is it called that."""
    short = [left for left, daily in map(_cooling, models) if not daily]
    if short:
        return GeminiQuota("你的 Gemini 用量已經用完了（達到上限，也可能只是每分鐘的限制）。稍等幾分鐘再按「重試」可以接著做。",
                           False, max(min(short), 5))
    return GeminiQuota("你的 Gemini 用量已經用完了（今天的額度用完，明天重置）。之後按「重試」可以接著做。", True, DAY_RETRY)


def _goal(job):
    """Wording for the translation language. The answer field is called zh whatever the language."""
    if job.get("target") == "en":
        return "natural colloquial English (the field is named zh, but it must contain ENGLISH)"
    return "natural colloquial Traditional Chinese as used in Taiwan (台灣繁體中文)"


def _headers(key):
    return {"x-goog-api-key": key, "Content-Type": "application/json"}


def _version_key(name):
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", name.split("/")[-1])[:1]] or [0]
    return nums[0]


def pick_model(key):
    """Use the configured model, else the newest stable 'gemini-X-flash' the key can use."""
    want = S.get("gemini_model")
    if want:
        return want
    if key in _model_cache:
        return _model_cache[key]
    r = requests.get(f"{API}/models", headers=_headers(key), params={"pageSize": 200}, timeout=20)
    if r.status_code in (400, 401, 403):
        raise GeminiError("Gemini API key 無效，請到設定重新貼上。")
    r.raise_for_status()
    names = [m["name"].split("/")[-1] for m in r.json().get("models", [])
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    bad = ("lite", "preview", "exp", "tts", "image", "live", "audio", "thinking", "embedding", "learnlm")
    flash = [n for n in names if re.fullmatch(r"gemini-\d+(\.\d+)?-flash(-\d+)?", n) and not any(b in n for b in bad)]
    if not flash:
        flash = [n for n in names if "flash" in n and not any(b in n for b in ("tts", "image", "live", "embedding"))]
    if not flash:
        raise GeminiError("這組 API key 找不到可用的 Gemini Flash 模型。")
    best = max(flash, key=_version_key)
    _model_cache[key] = best
    _fallbacks[key] = sorted((n for n in flash if n != best), key=_version_key, reverse=True)[:2]
    return best


def test_key(key):
    return pick_model(key)


def _cut_audio(ffmpeg, media, start, dur, out):
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", str(media),
           "-vn", "-ac", "1", "-ar", "16000", "-c:a", "libopus", "-b:a", "32k", str(out)]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:  # some ffmpeg builds lack libopus
        out = out.with_suffix(".mp3")
        cmd[cmd.index("libopus")] = "libmp3lame"
        subprocess.run(cmd[:-1] + [str(out)], capture_output=True, check=True)
    return out


def _call(key, model, parts, tries=5, timeout=420):
    glossary = words.note_all()
    if glossary:
        parts = [*parts, {"text": glossary}]
    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json", "responseSchema": SCHEMA},
    }
    def _set_thinking(m):  # less thinking = much faster, plenty for this task
        body["generationConfig"].pop("thinkingConfig", None)
        if re.match(r"gemini-([3-9]|\d\d)", m):
            body["generationConfig"]["thinkingConfig"] = {"thinkingLevel": "low"}

    chain = [model, *_fallbacks.get(key, [])]  # every model has a quota of its own
    ready = [m for m in chain if not _cooling(m)[0]]
    if not ready:
        soon = _spent(chain)
        if soon.daily or timeout <= 60 or soon.wait > 90:  # somebody is waiting, or it is no short wait
            raise soon
        time.sleep(soon.wait)
        ready = [m for m in chain if not _cooling(m)[0]] or chain
    model, spare = ready[0], ready[1:]
    _set_thinking(model)
    wait = 10 if timeout > 60 else 2
    for attempt in range(tries):
        try:
            r = requests.post(f"{API}/models/{model}:generateContent", headers=_headers(key), json=body, timeout=timeout)
        except (requests.Timeout, requests.ConnectionError):
            if spare and attempt < tries - 1:
                model = spare.pop(0)
                _set_thinking(model)
                continue
            if attempt == tries - 1:
                raise GeminiError("Gemini 沒有回應（逾時），稍後再試一次。")
            time.sleep(min(5, timeout / 10))
            continue
        if r.status_code == 400 and "thinking" in r.text.lower() and "thinkingConfig" in body["generationConfig"]:
            del body["generationConfig"]["thinkingConfig"]
            continue
        if r.status_code == 429:
            daily, pause = _limit(r)
            _exhausted[model] = (time.time() + pause, daily)
            which = ", ".join(re.findall(r'"quotaId"\s*:\s*"([^"]+)"', r.text))  # says whether it is the free tier
            print(f"Gemini limit on {model} ({'today' if daily else f'{pause:.0f}s'}) {which}", flush=True)
        if r.status_code in (429, 503) and spare and attempt < tries - 1:  # limit reached / overloaded: next model
            model = spare.pop(0)
            _set_thinking(model)
            print("Gemini busy, switching to", model, flush=True)
            continue
        if r.status_code == 429:
            if daily or timeout <= 60 or attempt == tries - 1:  # waiting a few seconds here cannot help
                raise _spent(chain)
            time.sleep(min(pause, 90))
            continue
        if r.status_code >= 500:
            if attempt == tries - 1:
                raise GeminiError("Gemini 伺服器忙碌，稍後按「重試」即可接續。")
            time.sleep(wait)
            wait = min(wait * 2, 90)
            continue
        if r.status_code in (400, 401, 403):
            raise GeminiError(f"Gemini 拒絕請求：{r.json().get('error', {}).get('message', r.text)[:200]}")
        r.raise_for_status()
        data = r.json()
        try:
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
            return json.loads(text).get("t", [])
        except Exception:  # noqa: BLE001  (blocked / empty / malformed)
            if attempt == tries - 1:
                return []
            time.sleep(3)
    return []


def refine(job, ffmpeg, tmpdir, save, set_stage, finish, readings):
    """Correct + translate all segments in place. Resumable: skips segments already marked 'g'."""
    key = S.get("gemini_key")
    model = pick_model(key)
    segs = job["segments"]
    lang_name = {"ja": "Japanese", "en": "English"}.get(job.get("lang"), "the original language")
    title = job.get("title") or ""
    target = "en" if job.get("target") == "en" else "zh"
    slang = ("Fan/stream slang: スパチャ=superchat, 草/w=lol, 配信=stream.\n" if target == "en"
             else "Fan/stream slang: スパチャ=SC/斗內, 草/w=笑死, 配信=直播.\n")
    sounds = "natural English equivalents (hahaha, eek, huh, whoa, boom)" if target == "en" else "natural Chinese equivalents (哈哈哈, 呀啊, 咦, 嗚哇, 咚)"
    keep = ("show it (e.g. end zh with haha or lol); render www / (笑) / 草 as lol" if target == "en"
            else "show it (e.g. end zh with 哈哈 or www); keep www / (笑) / 草 as www or 笑死 in zh")
    tmpdir = Path(tmpdir)
    tmpdir.mkdir(parents=True, exist_ok=True)

    # group segments into ~CHUNK_SEC windows
    groups, cur = [], []
    for s in segs:
        if cur and s["end"] - cur[0]["start"] > CHUNK_SEC:
            groups.append(cur)
            cur = []
        cur.append(s)
    if cur:
        groups.append(cur)

    set_stage(job, "refine", 0, f"Gemini 校正＋翻譯中 0/{len(groups)} 段（{model}）")
    prev_zh = []
    for gi, g in enumerate(groups):
        if all(s.get("g") for s in g):
            prev_zh = [s.get("zh", "") for s in g[-3:]]
            continue
        start = max(0.0, g[0]["start"] - 0.5)
        end = g[-1]["end"] + 0.5
        audio = _cut_audio(ffmpeg, job["media"], start, end - start, tmpdir / f"c{gi}.ogg")
        mime = "audio/ogg" if audio.suffix == ".ogg" else "audio/mp3"
        b64 = base64.b64encode(audio.read_bytes()).decode()
        audio.unlink(missing_ok=True)

        lines = [{"id": s["id"], "start": round(s["start"] - start, 1), "end": round(s["end"] - start, 1),
                  "draft": s.get("asr") or s["text"]} for s in g]
        origin = (
            "subtitles provided by the video uploader (usually accurate: change the wording only where the audio "
            "clearly differs)" if job.get("subs") else "automatic speech recognition")
        prompt = (
            f"You are a professional subtitle editor and translator. The audio is a {lang_name} clip "
            f"(video title: {title!r}), {end - start:.1f} seconds long. Below are draft subtitle lines from "
            f"{origin}; start/end are seconds from the beginning of THIS audio. The drafts often contain "
            "mis-heard words (names, slang, speech over music) and sometimes miss whole stretches of speech.\n"
            "Produce the final subtitle lines covering everything that is spoken:\n"
            f"1. src: what is actually said, in {lang_name} (anything spoken in another language, such as English, stays in "
            "that language; fix mistakes; natural spoken style; correct names of "
            "people/games from context).\n"
            f"2. zh: {_goal(job)}. {slang}"
            "3. start/end: precise times in seconds (relative to this audio) when that line is spoken.\n"
            "Rules:\n"
            "- Normally keep one output line per draft line with the same id and the same times.\n"
            f"- If a line would be longer than about {MAX_LINE_SEC} seconds or contains several sentences/speakers, "
            "SPLIT it into several lines that all use the same id, each with its own start/end.\n"
            "- If speech is missing from the drafts, ADD lines for it with id -1 and their own start/end.\n"
            "- Never put speech from a different time into a line. Output lines in time order, no overlaps.\n"
            "- Also write down laughter, screams, sighs, interjections and spoken or vocal onomatopoeia "
            "(e.g. あははは, きゃー, えっ, うわあ, ドーン said aloud) as they sound in src, and render them in zh with "
            f"{sounds}. If they happen on their own, give them their "
            "own line (id -1 if no draft covers it). Do not invent sounds that are not audible.\n"
            f"- Keep laughter in zh as well: if the speaker laughs while saying a line, {keep}.\n"
            "- If a draft line is wrong because it is only noise or music, replace it with what is audible.\n"
        )
        if prev_zh:
            prompt += "Previous translated lines for context: " + " / ".join(prev_zh) + "\n"
        prompt += "Draft lines:\n" + json.dumps(lines, ensure_ascii=False)

        result = _call(key, model, [{"inline_data": {"mime_type": mime, "data": b64}}, {"text": prompt}])
        new = _rebuild(g, result, start, end, job.get("lang") == "ja", lambda src, out: finish(src, out, target), readings)
        new = _keep_edited(g, new)
        pos = segs.index(g[0])
        segs[pos:pos + len(g)] = new
        for i, s in enumerate(segs):
            s["id"] = i
        prev_zh = [s.get("zh", "") for s in new[-3:]]
        job["progress"] = (gi + 1) / len(groups)
        job["message"] = f"Gemini 校正＋翻譯中 {gi + 1}/{len(groups)} 段（{model}）"
        save(job)
    return [s for s in segs if not s.get("zh")]


def _rebuild(g, result, base, wend, is_ja, polish, readings):
    """Turn Gemini's lines back into segments with absolute times.

    Lines that map 1:1 to a draft keep Whisper's times (more precise); split / added lines use
    Gemini's times, clamped to the window and made non-overlapping. Falls back to the drafts
    (marked g=0) if the answer is empty or its times are unusable."""
    by_draft = {s["id"]: s for s in g}
    items = []
    for r in result or []:
        if not isinstance(r, dict):
            continue
        src = (r.get("src") or "").strip()
        if not src:
            continue
        try:
            rid, a, b = int(r.get("id", -1)), float(r["start"]), float(r["end"])
        except (TypeError, ValueError, KeyError):
            continue
        items.append({"rid": rid, "a": a, "b": b, "src": src, "zh": (r.get("zh") or "").strip()})

    span = wend - base
    if not items or any(not (-1 <= it["a"] <= span + 1) for it in items):
        for s in g:
            s.setdefault("asr", s["text"])
            s["g"] = 0
        return g

    count = {}
    for it in items:
        count[it["rid"]] = count.get(it["rid"], 0) + 1
    out = []
    for it in items:
        d = by_draft.get(it["rid"])
        if d and count[it["rid"]] == 1:
            st, en = d["start"], d["end"]
        else:
            st, en = base + max(0.0, it["a"]), base + min(span, it["b"])
            if en <= st:
                en = st + 1.0
        seg = {"id": 0, "start": round(st, 2), "end": round(en, 2), "text": it["src"], "g": 1,
               "asr": d.get("asr", d["text"]) if d and count[it["rid"]] == 1 else ""}
        if is_ja:
            seg["words"] = readings(it["src"])
        if it["zh"]:
            seg["zh"] = polish(it["src"], it["zh"])
        out.append(seg)
    out.sort(key=lambda s: s["start"])
    for i in range(len(out) - 1):
        if out[i]["end"] > out[i + 1]["start"]:
            out[i]["end"] = max(out[i]["start"] + 0.3, out[i + 1]["start"])
    return out


def _keep_edited(old, new):
    """Lines the user fixed by hand win over whatever Gemini returned for the same time."""
    mine = [s for s in old if s.get("edited")]
    if not mine:
        return new

    def clashes(n):
        return any(min(n["end"], m["end"]) - max(n["start"], m["start"]) > 0.5 * (n["end"] - n["start"]) for m in mine)

    return sorted([n for n in new if n not in mine and not clashes(n)] + mine, key=lambda s: s["start"])


def redo_audio(job, ffmpeg, tmpdir, start, end):
    """Listen to one line again -> (text, zh)."""
    key = S.get("gemini_key")
    model = pick_model(key)
    a = max(0.0, start - 0.2)
    audio = _cut_audio(ffmpeg, job["media"], a, end - a + 0.2, Path(tmpdir) / "line.ogg")
    mime = "audio/ogg" if audio.suffix == ".ogg" else "audio/mp3"
    b64 = base64.b64encode(audio.read_bytes()).decode()
    audio.unlink(missing_ok=True)
    lang = {"ja": "Japanese", "en": "English"}.get(job.get("lang"), "the original language")
    prompt = (f"Video title: {job.get('title')!r}. Listen to this short {lang} clip and write exactly what is said or "
              f"vocalised (including laughter, screams, onomatopoeia) as src in {lang} (never translate src), and zh as "
              f"{_goal(job)}, keeping the laughter. Return one item with id 0, start 0 and "
              f"end {end - a:.1f}.")
    res = _call(key, model, [{"inline_data": {"mime_type": mime, "data": b64}}, {"text": prompt}], tries=3, timeout=30)
    items = [r for r in res if isinstance(r, dict) and r.get("src")]
    if not items:
        raise GeminiError("Gemini 沒有聽到內容，可以把時間範圍拉寬再試。")
    joiner = "" if job.get("lang") == "ja" else " "
    return joiner.join(r["src"].strip() for r in items), "".join(r.get("zh", "").strip() for r in items)


def redo_text(job, text):
    key = S.get("gemini_key")
    prompt = (f"Video title: {job.get('title')!r}. Translate this subtitle line; zh = {_goal(job)}. "
              "Keep laughter. Return one item with id 0, start 0, end 0, src = the line.\n" + text)
    res = _call(key, pick_model(key), [{"text": prompt}], tries=3, timeout=30)
    zh = "".join(r.get("zh", "").strip() for r in res if isinstance(r, dict))
    if not zh:
        raise GeminiError("Gemini 沒有回傳翻譯，請再試一次。")
    return zh


def translate_lines(job, save, set_stage, finish):
    """Translate (text only) every line that has no translation; timings and wording stay as they are."""
    key = S.get("gemini_key")
    model = pick_model(key)
    todo = [s for s in job["segments"] if "zh" not in s]
    target = "en" if job.get("target") == "en" else "zh"
    for i in range(0, len(todo), 40):
        chunk = todo[i:i + 40]
        set_stage(job, "translate", i / len(todo), f"Gemini 翻譯中 {i}/{len(todo)} 句（{model}）")
        prompt = (f"Video title: {job.get('title')!r}. Translate each subtitle line; zh = {_goal(job)}. Keep laughter "
                  "and names. Return exactly one item per line with the same id, src = the line, start 0, end 0.\n"
                  + json.dumps([{"id": s["id"], "text": s["text"]} for s in chunk], ensure_ascii=False))
        got = {r.get("id"): (r.get("zh") or "").strip() for r in _call(key, model, [{"text": prompt}]) if isinstance(r, dict)}
        for s in chunk:
            if got.get(s["id"]):
                s["zh"] = finish(s["text"], got[s["id"]], target)
        save(job)


def live_lines(job, wav, drafts):
    """Listen to the last few lines of a live stream -> {id: (src, zh)}. drafts: [{id, start, end, draft}].
    job["hear_only"]: only the original is wanted, the translation is made on this computer."""
    key = S.get("gemini_key")
    lang = {"ja": "Japanese", "en": "English"}.get(job.get("lang"), "the original language")
    wanted = ("zh = an empty string (the translation is made elsewhere)" if job.get("hear_only")
              else f"zh = {_goal(job)}, keeping laughter")
    prompt = (f"Live stream title: {job.get('title')!r}. The audio holds short {lang} sentences from the stream, one after "
              "another. The draft lines come from automatic speech recognition; start/end are seconds in this audio. For "
              f"every draft line return exactly one item with the same id: src = what is really said there, in {lang} "
              "(fix mis-heard words; speech in another language stays in that language), "
              f"{wanted}. Do not merge, split or add lines.\n" + json.dumps(drafts, ensure_ascii=False))
    parts = [{"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(wav).decode()}}, {"text": prompt}]
    res = _call(key, pick_model(key), parts, tries=3, timeout=20)
    return {r.get("id"): (r["src"].strip(), (r.get("zh") or "").strip())
            for r in res if isinstance(r, dict) and (r.get("src") or "").strip()}


def read_image(job, png):
    """Read the text inside a captured box of the video and translate it -> (text, zh)."""
    key = S.get("gemini_key")
    b64 = base64.b64encode(Path(png).read_bytes()).decode()
    prompt = (f"Video title: {job.get('title')!r}. This image is a region cut out of a video frame. Transcribe the "
              "text visible in it exactly, in its original language (never translate src; use \n between separate "
              f"lines), and give zh as {_goal(job)}. Return one item with id 0, start 0, end 0. "
              "If there is no readable text, return an empty list.")
    res = _call(key, pick_model(key), [{"inline_data": {"mime_type": "image/png", "data": b64}}, {"text": prompt}],
                tries=3, timeout=30)
    items = [r for r in res if isinstance(r, dict) and r.get("src", "").strip()]
    if not items:
        raise GeminiError("Gemini 在框起來的地方沒看到文字。")
    return ("\n".join(r["src"].strip() for r in items), "\n".join(r.get("zh", "").strip() for r in items).strip())
