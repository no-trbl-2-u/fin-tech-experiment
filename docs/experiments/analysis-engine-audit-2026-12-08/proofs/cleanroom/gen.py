"""Seeded synthetic daily bars (weekday dates, 2016-01-04 onward, all before 2024-12-02)."""
import math
import random
from datetime import date, timedelta
from pathlib import Path

import os, tempfile
OUT = Path(os.environ.get("SIM_OUT") or tempfile.gettempdir()) / "cleanroom" / "bars"   # never inside the checkout


def weekdays(start, n):
    d, out = start, []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(1)
    return out


def make(name, n, seed):
    rng = random.Random(seed)
    ds = weekdays(date(2016, 1, 4), n)
    p, rows = 100.0, []
    for i, d in enumerate(ds):
        if name == "trend":
            mu, sig, gap = 0.0007, 0.010, 0.004
        elif name == "chop":
            mu, sig, gap = -0.15 * math.log(p / 100.0) / 1, 0.012, 0.006
            mu = mu * 0.05
        elif name == "crash":
            mu, sig, gap = 0.0006, 0.009, 0.004
            if 600 <= i < 615:
                mu, sig, gap = -0.02, 0.03, 0.03     # crash with big gaps down
        elif name == "volregime":
            hi = i >= n // 2
            mu, sig, gap = (0.0004, 0.028, 0.012) if hi else (0.0005, 0.005, 0.002)
        g = rng.gauss(0, gap) + (-0.02 if name == "crash" and 600 <= i < 615 else 0)
        o = p * math.exp(g)
        c = o * math.exp(rng.gauss(mu, sig))
        h = max(o, c) * (1 + abs(rng.gauss(0, 0.003)))
        lo = min(o, c) * (1 - abs(rng.gauss(0, 0.003)))
        v = int(1e6 * (1 + rng.random()))
        rows.append((d, o, h, lo, c, v))
        p = c
    return rows


SERIES = {"trend": (1500, 11), "chop": (1200, 12), "crash": (1000, 13), "volregime": (1600, 14)}


def write_all():
    OUT.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, (n, seed) in SERIES.items():
        rows = make(name, n, seed)
        assert rows[-1][0] <= date(2024, 12, 2)
        p = OUT / f"{name}.csv"
        with open(p, "w") as f:
            f.write("date,open,high,low,close,volume\n")
            for d, o, h, lo, c, v in rows:
                f.write(f"{d.isoformat()},{o!r},{h!r},{lo!r},{c!r},{v}\n")
        paths[name] = p
    return paths


if __name__ == "__main__":
    for k, v in write_all().items():
        print(k, v)
