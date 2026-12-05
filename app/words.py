"""The user's own words, like the phrases one teaches an input method: names and terms (the word as written, how it
is read, how to translate it) that recognition, furigana and both translators should get right.
Lives in data/words.json."""
import json
import os
import re
import threading

import paths

PATH = paths.HOME / "data" / "words.json"
LIMIT = 500
_lock = threading.RLock()
_cache = (None, [])  # (time the file was written, its words)

_ROWS = {"": "あいうえお", "k": "かきくけこ", "s": "さしすせそ", "t": "たちつてと", "n": "なにぬねの", "h": "はひふへほ",
         "m": "まみむめも", "r": "らりるれろ", "g": "がぎぐげご", "z": "ざじずぜぞ", "d": "だぢづでど", "b": "ばびぶべぼ",
         "p": "ぱぴぷぺぽ"}
_ROMAJI = {c + v: kana for c, row in _ROWS.items() for v, kana in zip("aiueo", row)}
_ROMAJI.update({"ya": "や", "yu": "ゆ", "yo": "よ", "wa": "わ", "wo": "を", "nn": "ん", "-": "ー", "shi": "し", "chi": "ち",
                "tsu": "つ", "fu": "ふ", "ji": "じ", "fa": "ふぁ", "fi": "ふぃ", "fe": "ふぇ", "fo": "ふぉ", "vu": "ゔ",
                "va": "ゔぁ", "vi": "ゔぃ", "ve": "ゔぇ", "vo": "ゔぉ", "she": "しぇ", "che": "ちぇ", "je": "じぇ",
                "ti": "てぃ", "di": "でぃ", "du": "どぅ", "wi": "うぃ", "we": "うぇ"})
for _start, _kana in (("ky", "き"), ("sh", "し"), ("sy", "し"), ("ch", "ち"), ("ty", "ち"), ("ny", "に"), ("hy", "ひ"),
                      ("my", "み"), ("ry", "り"), ("gy", "ぎ"), ("j", "じ"), ("jy", "じ"), ("zy", "じ"), ("by", "び"), ("py", "ぴ")):
    _ROMAJI.update({_start + v: _kana + small for v, small in (("a", "ゃ"), ("u", "ゅ"), ("o", "ょ"))})


def kana(reading):
    """A reading typed in romaji becomes hiragana; anything else (or romaji that is not Japanese) stays as typed."""
    text = reading.strip()
    if not re.fullmatch(r"[A-Za-z' \-]+", text):
        return text
    rest, out = text.lower().replace(" ", ""), ""
    while rest:
        if len(rest) > 2 and rest[:2] == "nn" and rest[2] in "aiueoy":  # konnichiwa: ん, then にち
            out, rest = out + "ん", rest[1:]
            continue
        if len(rest) > 1 and rest[0] == rest[1] and rest[0] not in "aiueon-'":  # kk, tt …: a small tsu
            out, rest = out + "っ", rest[1:]
            continue
        for size in (3, 2, 1):
            if rest[:size] in _ROMAJI:
                out, rest = out + _ROMAJI[rest[:size]], rest[size:]
                break
        else:
            if rest[0] in "n'":
                out, rest = out + ("ん" if rest[0] == "n" else ""), rest[1:]
            else:
                return text
    return out


def load():
    return [dict(x) for x in _items()]


def _items():
    """The list as last read from the file, for looking things up: not to be altered."""
    global _cache
    with _lock:
        try:
            written = PATH.stat().st_mtime_ns
            if written != _cache[0]:
                _cache = (written, clean(json.loads(PATH.read_text(encoding="utf-8"))))
        except (OSError, ValueError):
            return []
        return _cache[1]


def clean(items):
    if not isinstance(items, list):
        raise ValueError("words")
    out, seen = [], set()
    for x in items:
        if not isinstance(x, dict):
            raise ValueError("words")
        word, reading, meaning = (" ".join(str(x.get(k) or "").split()) for k in ("word", "reading", "meaning"))
        if word and word not in seen:
            seen.add(word)
            out.append({"word": word[:60], "reading": kana(reading)[:80], "meaning": meaning[:80]})
    return out[:LIMIT]


def save(items):
    global _cache
    with _lock:
        items = clean(items)
        PATH.parent.mkdir(parents=True, exist_ok=True)
        new = PATH.with_name(PATH.name + ".tmp")
        new.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(new, PATH)
        _cache = (None, [])
        return items


def _in(word, text):
    """Where a word stands in a text, or -1. Latin words only count as whole words."""
    if word.isascii():
        found = re.search(r"(?<![A-Za-z0-9])" + re.escape(word) + r"(?![A-Za-z0-9])", text, re.IGNORECASE)
        return found.start() if found else -1
    return text.find(word)


def split(text):
    """The first listed word with a reading found in the text -> (before, the matched text, entry, after), or None."""
    found = []
    for entry in _items():
        at = _in(entry["word"], text) if entry["reading"] else -1
        if at >= 0:
            found.append((at, -len(entry["word"]), entry))
    if not found:
        return None
    at, size, entry = min(found, key=lambda x: x[:2])
    return text[:at], text[at:at - size], entry, text[at - size:]


def _sound(text):
    """Katakana and hiragana are the same sounds, and recognition writes ヴィ or ビ as it pleases."""
    text = "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in text)
    for odd, plain in (("ゔぁ", "ば"), ("ゔぃ", "び"), ("ゔぇ", "べ"), ("ゔぉ", "ぼ"), ("ゔ", "ぶ")):
        text = text.replace(odd, plain)
    return text


def written(entry, text):
    return _in(entry["word"], text) >= 0


def any_written(text):
    return any(written(x, text) for x in _items())


def concerns(entry, text, heard=None):
    """Heard or written in a line: by the word itself, or by its reading (recognition may only get the sound).
    heard: the line's sound, if the caller has worked it out already."""
    if written(entry, text):
        return True
    return len(entry["reading"]) >= 3 and _sound(entry["reading"]) in (_sound(text) if heard is None else heard)


def matching(text):
    heard = _sound(text)
    return [x for x in _items() if concerns(x, text, heard)]


def changed(old, new):
    """Entries that were added, altered or taken out between two lists."""
    before, after = ({x["word"]: x for x in items} for items in (old, new))
    return ([x for w, x in after.items() if before.get(w) != x] + [x for w, x in before.items() if w not in after])


def unmet(entries, text, zh, say=lambda s: s):
    """Entries whose translation a line should show and does not. say: the wording as translations are polished."""
    return [x for x in entries if x["meaning"] and concerns(x, text) and x["meaning"] not in zh and say(x["meaning"]) not in zh]


def exact(text):
    """The user's translation of a line that is nothing but one listed word, else ""."""
    text = text.strip(" 。、!！?？.")
    return next((x["meaning"] for x in _items() if x["word"] == text and x["meaning"]), "")


def _entry(x):
    return x["word"] + (f"（{x['reading']}）" if x["reading"] else "") + (f" → {x['meaning']}" if x["meaning"] else "")


def note(text):
    """For the local translator: how to translate the listed words that this text has. "" if it has none."""
    found = matching(text)
    if not found:
        return ""
    return ("\nGlossary from the user, always follow it (word（reading） → translation; without a translation it is a "
            "name or term to keep recognisable): " + "；".join(map(_entry, found[:30])))


def note_all():
    """For Gemini, which also listens: the whole list."""
    items = _items()
    if not items:
        return ""
    return ("Glossary from the user (names and terms of these videos). Only when one is really, clearly spoken or seen, "
            "write it in src as listed (never put a listed word where something else, noise or music is heard), and in the translation use the rendering given after the arrow (put it into the requested "
            "language if that differs): " + "；".join(map(_entry, items[:200])))


def hotwords():
    """Hint for speech recognition: the words to expect, or None."""
    text = " ".join(x["word"] for x in _items())
    return text[:200].strip() or None
