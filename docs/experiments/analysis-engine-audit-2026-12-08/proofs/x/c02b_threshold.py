"""Candidate 2: the smallest open-over-close gap at which an all-in crypto buy is refused (real config/costs.yaml, synthetic bars)."""
from h import *
from engine.backtest import run
from engine.data import SessionClock, build_bar
import yaml
costs = yaml.safe_load(open(REPO + "/config/costs.yaml")); cc = SessionClock(asset_class="crypto")
ds = [date(2024, 1, 1) + timedelta(days=i) for i in range(4)]
class T:
    def target_weights(s, b, c): return {"BTC/USD": 1.0} if len(b) >= 2 else {"BTC/USD": 0.0}
for gap in (0.003, 0.005, 0.0065, 0.007, 0.0075, 0.008, 0.012):
    op = [100, 100, 100 * (1 + gap), 100 * (1 + gap)]
    bars = [build_bar("BTC/USD", d, o, o, o, o, 1, cc) for d, o in zip(ds, op)]
    br, L = broker(10000, costs)
    run(T(), tuple(bars), br, L, ds[0], ds[-1] + timedelta(days=1), asset_class="crypto")
    print(f"gap {gap*100:5.2f}%: held {br.positions()}, refusals {[r['payload']['reasons'] for r in L if r['kind']=='refusal']}")
