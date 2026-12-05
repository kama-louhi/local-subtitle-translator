"""What was said in the streams that were followed: one readable text file each, in data/live-records."""
import os
import re
from datetime import datetime

import paths

DIR = paths.HOME / "data" / "live-records"


def new(title, started):
    """A file name that is not taken yet."""
    safe = " ".join(re.sub(r'[\\/:*?"<>|#%\x00-\x1f]', " ", title).split())[:60].strip(" .") or "live"
    stem = f"{datetime.fromtimestamp(started):%Y-%m-%d_%H%M} {safe}"
    name, n = stem + ".txt", 1
    while (DIR / name).exists():
        n += 1
        name = f"{stem} ({n}).txt"
    return name


def _stamp(line, archive):
    if archive:  # the place in the video
        s = int(line.get("when") or 0)
        return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"
    return f"{datetime.fromtimestamp(line.get('when') or line.get('at') or 0):%H:%M:%S}"


def write(name, title, url, started, lines, archive):
    if archive:
        lines = sorted(lines, key=lambda x: x.get("when") or 0)
    out = [title, url, f"{datetime.fromtimestamp(started):%Y-%m-%d %H:%M}", ""]
    for x in lines:
        tag = "［畫面］" if x.get("shot") else ""
        out.append(f"[{_stamp(x, archive)}] {tag}" + " ".join(x["text"].split()))
        if x.get("zh"):
            out.append("    " + " ".join(x["zh"].split()))
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = DIR / "writing.tmp"
    tmp.write_text("\n".join(out) + "\n", encoding="utf-8-sig")
    os.replace(tmp, DIR / name)


def listing():
    """Newest first."""
    found = sorted(DIR.glob("*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [{"name": p.name, "size": p.stat().st_size} for p in found]


def path(name):
    """The record of that name; KeyError if there is none (the name never leads out of the folder)."""
    if name not in {x["name"] for x in listing()}:
        raise KeyError(name)
    return DIR / name


def read(name):
    return path(name).read_text(encoding="utf-8-sig")


def delete(name):
    path(name).unlink()


def open_folder():
    DIR.mkdir(parents=True, exist_ok=True)
    os.startfile(DIR)  # noqa: S606  our own folder, in Explorer
