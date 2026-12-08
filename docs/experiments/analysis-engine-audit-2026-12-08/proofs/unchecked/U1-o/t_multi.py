"""run_multi checks on synthetic bars. Hand-known answers in comments."""
import sys, tempfile, json
from datetime import date, timedelta, datetime, timezone
from pathlib import Path
sys.path.insert(0, "/home/user/fin-tech-experiment/tests")
from helpers import relaxed_limits, costs
from engine.data import SessionClock, build_bar, Bar
from engine.backtest import run_multi
from engine.broker import SimBroker
from engine.ledger import Ledger
from engine.strategies import Rotate, TrendSMA

CLOCK = SessionClock(use_calendar=False)
D = [date(2020, 1, 6) + timedelta(days=i) for i in range(40)]
D = [d for d in D if d.weekday() < 5][:20]


def mk(sym, prices):
    return tuple(build_bar(sym, d, o, max(o, c), min(o, c), c, 1000, CLOCK) for d, (o, c) in zip(D, prices))


def fresh(cost=None, fractional=True, cash=10_000, rate=None):
    tmp = tempfile.mkdtemp()
    led = Ledger(Path(tmp) / "l.jsonl")
    b = SimBroker(cash, relaxed_limits(), cost or costs(), led, fractional=fractional, cash_rate=rate)
    return b, led


class Sched:
    """Target weights by session index (decided at that close)."""
    def __init__(self, plan): self.plan = plan
    def target_weights(self, bars, ctx):
        d = max(b.date for b in bars)
        i = D.index(d)
        w = {"A": 0.0, "B": 0.0}
        k = max(j for j in self.plan if j <= i)
        w.update(self.plan[k])
        return w


# ---- T1: money conservation across two symbols with costs ----
import random
random.seed(1)
pa, pb = [], []
a = b_ = 100.0
for i in range(20):
    oa = a * (1 + random.uniform(-.03, .03)); a = oa * (1 + random.uniform(-.03, .03)); pa.append((oa, a))
    ob = b_ * (1 + random.uniform(-.03, .03)); b_ = ob * (1 + random.uniform(-.03, .03)); pb.append((ob, b_))
A, B = mk("A", pa), mk("B", pb)
plan = {0: {"A": 1.0}, 3: {"B": 1.0}, 6: {"A": 0.5, "B": 0.5}, 9: {"A": 0.0}, 12: {"A": 1.0}, 15: {"B": 1.0}}
br, led = fresh(costs(half_spread_bps=5, slippage_bps=3, commission_usd=1.0))
curve = run_multi(Sched(plan), {"A": A, "B": B}, br, led, D[0], D[-1])
cash = 10_000.0; pos = {"A": 0.0, "B": 0.0}; worst = 1e18
fills = [r["payload"] for r in led if r["kind"] == "fill"]
by = {}
for f in fills:
    by.setdefault(f["date"], []).append(f)
closes = {"A": {b.date: b.close for b in A}, "B": {b.date: b.close for b in B}}
maxerr = 0.0
for p in curve:
    for f in by.get(p.date.isoformat(), []):
        if f["side"] == "buy":
            cash -= f["qty"] * f["price"] + f["fee"]; pos[f["symbol"]] += f["qty"]
        else:
            cash += f["qty"] * f["price"] - f["fee"]; pos[f["symbol"]] -= f["qty"]
        worst = min(worst, cash)
    eq = cash + sum(q * closes[s][p.date] for s, q in pos.items())
    maxerr = max(maxerr, abs(eq - p.equity))
print("T1 fills", len(fills), "refusals", sum(1 for r in led if r["kind"] == "refusal"),
      "max |recomputed equity - curve|", round(maxerr, 9), "min cash", round(worst, 4))
# also: no fill on its own signal bar
dec_dates = [r["payload"]["sim_date"] for r in led if r["kind"] == "decision"]
print("T1 fills with date <= signal_date:", sum(1 for f in fills if f["date"] <= f["signal_date"]))
# look-ahead: decision at close i used only bars <= D[i]
class Probe:
    seen = []
    def target_weights(self, bars, ctx):
        Probe.seen.append((ctx.now, max(b.date for b in bars), max(b.known_at for b in bars)))
        return {"A": 1.0}
br, led = fresh()
run_multi(Probe(), {"A": A, "B": B}, br, led, D[0], D[-1])
print("T1 probe: any bar with known_at > now:", any(k > n for n, _, k in Probe.seen))

# ---- T2: whole-share switch: cut room is floor_qty (6 dp), not whole shares ----
# A = 100 flat until switch; B = 30. Hold A (99 shares of 100 at 10k), switch to B at close of index 3,
# A gaps down 5% at open of index 4 -> sells for less, buy of B is cut. Right answer: a whole-share cut
# (floor of cash / (30*1.005)) shares of B filled. Wrong: a fractional qty refused in whole-shares mode.
pa = [(100, 100)] * 4 + [(95, 95)] * 16
pb = [(30, 30)] * 20
A, B = mk("A", pa), mk("B", pb)
br, led = fresh(fractional=False)
curve = run_multi(Sched({0: {"A": 1.0}, 3: {"B": 1.0}}), {"A": A, "B": B}, br, led, D[0], D[-1], fractional=False)
for r in led:
    if r["kind"] in ("fill", "refusal", "note"):
        p = r["payload"]
        print("T2", r["kind"], {k: p.get(k) for k in ("symbol", "side", "qty", "msg", "reasons", "sized_qty", "order")})
print("T2 positions at end", br.positions(), "cash", round(br.cash(), 2))

# ---- T3: whole-share buy after a gap up > sizing buffer is refused and never retried ----
pa = [(100, 100)] + [(102, 102)] * 19     # all-in buy decided at close 0 (100), open of 1 is 102 (+2%)
A, B = mk("A", pa), mk("B", [(30, 30)] * 20)
for frac in (True, False):
    br, led = fresh(fractional=frac)
    curve = run_multi(Sched({0: {"A": 1.0}}), {"A": A, "B": B}, br, led, D[0], D[-1], fractional=frac)
    print(f"T3 fractional={frac}: fills", sum(1 for r in led if r["kind"] == "fill"),
          "refusals", [r["payload"]["reasons"] for r in led if r["kind"] == "refusal"],
          "end positions", br.positions(), "end equity", round(curve[-1].equity, 2))

# ---- T4: interest credited once per date with two symbols, and never on cash <= 0 ----
rate = {d: 0.001 for d in D}
A, B = mk("A", [(100, 100)] * 20), mk("B", [(30, 30)] * 20)
br, led = fresh(rate=rate)
curve = run_multi(Sched({0: {}}), {"A": A, "B": B}, br, led, D[0], D[-1])
print("T4 interest", round(br.interest, 6), "expected", round(10_000 * (1.001 ** 19 - 1), 6))
# all-in: cash ~ 0 after buy; interest only on leftover
br, led = fresh(rate=rate)
curve = run_multi(Sched({0: {"A": 1.0}}), {"A": A, "B": B}, br, led, D[0], D[-1])
print("T4 all-in: cash after", round(br.cash(), 4), "interest", round(br.interest, 6))

# ---- T5: secondary feed known later than the primary: sizing equity uses an unseen close ----
from engine.data import SessionClock as SC
CRY = SC(asset_class="crypto") if "asset_class" in SC.__init__.__code__.co_varnames else None
late = []
for d, (o, c) in zip(D, [(30, 30)] * 3 + [(30, 60)] + [(60, 60)] * 16):
    k = datetime(d.year, d.month, d.day, tzinfo=timezone.utc) + timedelta(days=1)   # known next 00:00 UTC
    late.append(Bar("B", d, float(o), float(max(o, c)), float(min(o, c)), float(c), 1.0, k))
A = mk("A", [(100, 100)] * 20)
seen = {}
class S5:
    def target_weights(self, bars, ctx):
        d = max(b.date for b in bars if b.symbol == "A"); i = D.index(d)
        seen[i] = max((b.close for b in bars if b.symbol == "B" and b.date == max(x.date for x in bars if x.symbol == "B")), default=None)
        return {"B": 1.0, "A": 0.0} if i < 3 else {"A": 1.0, "B": 0.0}
br, led = fresh()
cv = run_multi(S5(), {"A": A, "B": tuple(late)}, br, led, D[1], D[-1]); print("T5 equity at closes 2..5", [round(p.equity) for p in cv[1:5]])
o = [r["payload"]["order"] for r in led if r["kind"] == "order"]
print("T5 strategy saw B close at decision 3:", seen[3], "; orders:",
      [(x["symbol"], x["side"], round(x["qty"], 3), x["est_price"], x["signal_date"]) for x in o])
