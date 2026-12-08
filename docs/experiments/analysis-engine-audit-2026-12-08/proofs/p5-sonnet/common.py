import csv, math, random, json, os
from datetime import date, timedelta
W = "/tmp/engine-audit-proofs/p5-sonnet/work"
def weekdays(a, b):
    d = a
    while d <= b:
        if d.weekday() < 5: yield d
        d += timedelta(days=1)
def make_csv(path, a=date(2022,1,3), b=date(2025,3,31), seed=1, drift=0.0004, vol=0.01, start=100.0, skip=()):
    rnd = random.Random(seed); p = start
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["date","open","high","low","close","volume"])
        for d in weekdays(a, b):
            if d in skip: continue
            o = p; p = p*math.exp(drift + vol*rnd.gauss(0,1))
            w.writerow([d.isoformat(), f"{o:.4f}", f"{max(o,p)*1.001:.4f}", f"{min(o,p)*0.999:.4f}", f"{p:.4f}", 1000000])
