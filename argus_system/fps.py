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
    last_index = {}
    last_timestamp = {}
    newest = None
    for index, row in enumerate(rows):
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
            last_index[name] = index
            try:
                timestamp = float(row.get("TimeInSeconds") or row.get("CPUStartTime"))
                if math.isfinite(timestamp) and row.get("TimeInSeconds"):
                    last_timestamp[name] = timestamp
                    newest = timestamp if newest is None else max(newest, timestamp)
            except (ValueError, TypeError):
                pass
    if not by_app:
        return None
    if application:
        chosen = next((name for name in by_app if name.casefold() == application.casefold()), None)
        if not chosen:
            return None
    else:
        chosen = max(by_app, key=lambda name: len(by_app[name]))
    # Do not report older frames for a game that stopped while another app kept logging.
    if newest is not None and chosen in last_timestamp and newest-last_timestamp[chosen] > 5:
        return None
    if len(rows) - 1 - last_index[chosen] > 240:
        return None
    values = by_app[chosen][-120:]
    worst=sorted(values,reverse=True)[:max(1,math.ceil(len(values)*0.01))]
    return {"application": chosen, "fps": round(1000*len(values)/sum(values), 1),
            "frame_ms": round(sum(values)/len(values), 2), "samples": len(values),
            "low_1pct_fps": round(1000*len(worst)/sum(worst),1) if len(values)>=100 else None}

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
