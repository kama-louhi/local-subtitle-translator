"""One progress value for the whole job.

Every step reports its own 0-1 progress; here each step gets a slice of a single bar that only moves forward.
Slices end at a fixed point, so a skipped step (local file, uploaded subtitles) simply gives its room to the next.
"""

_END = {"download": 0.20, "remux": 0.22, "subs": 0.23, "transcribe": 0.42, "refine": 0.96, "translate": 1.0}


def track(job):
    """Update job["overall"] and job["ceiling"] (how far the bar may drift while waiting for the next report)."""
    status = job.get("status")
    if status == "done":
        job.update(overall=1.0, ceiling=1.0)
        job.pop("span", None)
    elif status == "queued":
        job.update(overall=0.0, ceiling=0.0)
        job.pop("span", None)
    elif status == "running":
        stage = job.get("stage", "")
        now = job.get("overall", 0.0)
        span = job.get("span")
        if not span or span[0] != stage:
            end = _END.get(stage, now + (1 - now) * 0.3)  # other steps (model download) take part of what is left
            span = job["span"] = [stage, now, max(end, now)]
        _, start, end = span
        done = min(max(job.get("progress") or 0.0, 0.0), 1.0)
        job["overall"] = round(max(now, start + (end - start) * done), 4)
        job["ceiling"] = round(max(job["overall"], min(end, job["overall"] + (end - start) * (0.35 if done == 0 else 0.08))), 4)  # more while loading
