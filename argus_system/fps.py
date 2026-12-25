"""Read a user-selected live PresentMon CSV. Never inject into or hook games."""
import csv
import io
import math
import os
from pathlib import Path
import time

def parse_csv(text, application=None):
    rows = list(csv.DictReader(io.StringIO(text)))
    by_app = {}
    for row in rows:
        name = row.get("Application") or row.get("ProcessName")
        if not name:
            continue
        # PresentMon v1 and v2 per-frame timing in milliseconds.
        raw = row.get("MsBetweenPresents") or row.get("FrameTime") or row.get("FrameTimeMs")
        try:
            ms = float(raw)
        except (ValueError, TypeError):
            continue
        if math.isfinite(ms) and 0.1 <= ms <= 10000:
            by_app.setdefault(name, []).append(ms)
    if not by_app:
        return None
    if application:
        chosen = next((name for name in by_app if name.casefold() == application.casefold()), None)
        if not chosen:
            return None
    else:
        chosen = max(by_app, key=lambda name: len(by_app[name]))
    values = by_app[chosen][-120:]
    return {"application": chosen, "fps": round(1000*len(values)/sum(values), 1),
            "frame_ms": round(sum(values)/len(values), 2), "samples": len(values)}

def read_live(path, application=None, max_age=5):
    if not path:
        return None
    try:
        file = Path(path)
        if time.time() - file.stat().st_mtime > max_age:
            return None
        with file.open("rb") as f:
            header = f.readline(65536)
            offset = max(f.tell(), file.stat().st_size - 256*1024)
            if offset > f.tell():
                f.seek(offset)
                f.readline()  # Skip a partial first line.
            tail = f.read(256*1024)
        if tail and not tail.endswith(b"\n"):
            tail = tail[:tail.rfind(b"\n")+1]
        return parse_csv((header+tail).decode("utf-8-sig", errors="replace"), application)
    except (OSError, ValueError):
        return None
