import random, math, sys
from datetime import date, timedelta
out = sys.argv[1]
def series(seed, start=date(1986,1,2), end=date(2024,12,10)):
    r = random.Random(seed); p = 100.0; d = start; rows = []
    while d <= end:
        if d.weekday() < 5:
            p *= math.exp(r.gauss(0.0003, 0.012))
            rows.append((d, p))
        d += timedelta(days=1)
    return rows
for sym, seed in (("SPY", 1), ("QQQ", 2)):
    with open(f"{out}/{sym}.csv", "w") as f:
        f.write("date,open,high,low,close,volume\n")
        for d, p in series(seed):
            f.write(f"{d},{p:.4f},{p*1.001:.4f},{p*0.999:.4f},{p:.4f},1000000\n")
