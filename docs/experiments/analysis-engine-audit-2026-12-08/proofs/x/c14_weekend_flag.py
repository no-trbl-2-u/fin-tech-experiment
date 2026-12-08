"""Candidate 14 on the ORIGINAL: buyhold + vol target 0.15, daily_paper_run's flags vs the simulator's flags.
Synthetic bars (random walk, volatility regimes), 104 weeks per seed, 6 seeds. No real data."""
import sys, random, statistics, tempfile, os
from datetime import date, datetime, timedelta, timezone
ROOT = "."   # the repo root: run from there, as run_all.sh does
sys.path[:0] = [ROOT + "/scripts", ROOT + "/tests"]
import daily_paper_run as dpr
from helpers import relaxed_limits, costs
from engine.backtest import run
from engine.broker import SimBroker
from engine.data import ClockGate, SessionClock, build_bar
from engine.ledger import Ledger
from engine.strategies import BuyAndHold, VolTarget, Context

def weekdays(start, n):
    d, out = start, []
    while len(out) < n:
        if d.weekday() < 5: out.append(d)
        d += timedelta(days=1)
    return out

class PaperFlags:
    """The strategy as daily_paper_run builds it: flags from its own functions at the 23:43 UTC cron time."""
    def __init__(self, inner): self.inner = inner
    def target_weights(self, bars, ctx):
        now = datetime(ctx.now.year, ctx.now.month, ctx.now.day, 23, 43, tzinfo=timezone.utc)
        return self.inner.target_weights(bars, Context(ctx.now, dpr.month_end_flag(bars, now), dpr.week_end_flag(bars, now)))

def make(seed, weeks=104):
    rng = random.Random(seed); ds = weekdays(date(2025, 1, 6), weeks * 5)
    clock = SessionClock(use_calendar=False); p, bars = 100.0, []
    sd = 0.010
    for i, d in enumerate(ds):
        if i % 25 == 0: sd = rng.choice([0.006, 0.009, 0.012, 0.016, 0.022])   # volatility regime moves every 5 weeks
        o = p; p *= 1 + rng.gauss(0.0004, sd)
        bars.append(build_bar("QQQ", d, o, max(o, p), min(o, p), p, 1e6, clock))
    return tuple(bars), ds

def sim(strategy, bars, ds):
    led = Ledger(os.path.join(tempfile.mkdtemp(prefix="c14-"), "l.jsonl"))
    br = SimBroker(2000.0, relaxed_limits(), costs(), led)
    curve = run(strategy, bars, br, led, ds[0], ds[-1])
    return curve, led

fridays = diff_fr = 0; gaps = []; weeks_total = 0; wk_diff = 0
for seed in range(6):
    bars, ds = make(seed)
    gate = ClockGate(bars)
    bt = VolTarget(BuyAndHold("QQQ"), 0.15)
    for i, d in enumerate(ds[:-1]):
        now = datetime(d.year, d.month, d.day, 23, 43, tzinfo=timezone.utc); vis = gate.visible(now)
        nxt = ds[i + 1]
        bw = nxt.isocalendar()[:2] != d.isocalendar()[:2]
        pa = bt.target_weights(vis, Context(now, dpr.month_end_flag(vis, now), dpr.week_end_flag(vis, now)))["QQQ"]
        ba = bt.target_weights(vis, Context(now, False, bw))["QQQ"]
        if bw:
            fridays += 1; diff_fr += (pa != ba)
        elif pa != ba: print("non-friday difference", d)
    c1, _ = sim(VolTarget(BuyAndHold("QQQ"), 0.15), bars, ds)
    c2, _ = sim(PaperFlags(VolTarget(BuyAndHold("QQQ"), 0.15)), bars, ds)
    r1, r2 = c1[-1].equity / c1[0].equity - 1, c2[-1].equity / c2[0].equity - 1
    gaps.append((r1 - r2) * 100)
    print(f"seed {seed}: sim total return {r1*100:7.2f}%  paper-flags {r2*100:7.2f}%  gap {(r1-r2)*100:+.2f} points")
print(f"Fridays {fridays}, paper target != simulator target on {diff_fr} ({100*diff_fr/fridays:.0f}%) ; weeks per seed 104")
print(f"return gap over 104 weeks, points: mean {statistics.mean(gaps):+.2f}, min {min(gaps):+.2f}, max {max(gaps):+.2f}, mean abs {statistics.mean(abs(g) for g in gaps):.2f}")
