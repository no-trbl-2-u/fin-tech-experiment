# Synthetic 24/7 daily series: returns alternate +s, -s (constant daily sigma s).
import math
from datetime import date, timedelta
from engine.data import SessionClock, build_bar
from engine.strategies import BuyAndHold, VolTarget, Context

clock = SessionClock(asset_class="crypto")
s = 0.011
closes = [100.0]
for i in range(60):
    closes.append(closes[-1] * (1 + (s if i % 2 == 0 else -s)))
start = date(2021, 1, 1)
bars = tuple(build_bar("BTC/USD", start + timedelta(days=i), c, c, c, c, 1.0, clock)
             for i, c in enumerate(closes))
ctx = Context(bars[-1].known_at, False, True)   # is_week_end True: use all bars
vt = VolTarget(BuyAndHold("BTC/USD"), target=0.15, lookback=21, step=0.25)
actual = vt.scale(bars, ctx)

last = closes[-22:]                      # lookback+1 closes
rets = [last[i] / last[i - 1] - 1 for i in range(1, len(last))]
mean = sum(rets) / len(rets)
sd = math.sqrt(sum((r - mean) ** 2 for r in rets) / (len(rets) - 1))
for ppy in (252, 365):
    vol = sd * math.sqrt(ppy)
    raw = min(1.0, 0.15 / vol)
    print(f"ppy={ppy}: annual vol={vol:.4f}, raw={raw:.4f}, step-rounded={math.floor(raw/0.25+1e-9)*0.25}")
print("VolTarget.scale returned:", actual)
