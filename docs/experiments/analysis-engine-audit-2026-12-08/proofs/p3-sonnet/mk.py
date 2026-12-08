import csv, os, json, math
from datetime import date, timedelta, datetime, timezone

def weekdays(a, b):
    d = a
    while d <= b:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)

def write(dirpath, sym, rows, adjustment="all"):
    os.makedirs(dirpath, exist_ok=True)
    fn = os.path.join(dirpath, sym.replace("/", "_") + ".csv")
    with open(fn, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["date", "open", "high", "low", "close", "volume"])
        for r in rows:
            w.writerow(r)
    with open(fn[:-4] + ".meta.json", "w") as f:
        json.dump({"asset_class": "us_equity", "symbol": sym, "feed": "iex", "adjustment": adjustment}, f)

def series(start, end, f, skip=()):
    """rows (date,o,h,l,c,v); f(i)-> (open, close)"""
    out = []
    for i, d in enumerate(weekdays(start, end)):
        if d in skip:
            continue
        o, c = f(i, d)
        out.append((d.isoformat(), o, max(o, c) * 1.001, min(o, c) * 0.999, c, 1000))
    return out

def wave(base, amp=0.02):
    def f(i, d):
        o = base * (1 + 0.0005 * i + amp * math.sin(i / 7.0))
        c = base * (1 + 0.0005 * i + amp * math.sin(i / 7.0 + 0.3))
        return round(o, 4), round(c, 4)
    return f
