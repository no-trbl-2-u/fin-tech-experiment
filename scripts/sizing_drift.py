"""Drift between the paper run's fixed $2,000 sizing and the simulator's compounding slice (25.3, P4-A, D55).

  python3 scripts/sizing_drift.py [--seed 1] [--paths 20] [--days 250] [--warmup 250]

ADR-0024 sizes the paper run to a fixed $2,000 every day: a gain is sold back to $2,000 and a loss is topped up
from the account. The simulator (engine/backtest.py) starts a slice at $2,000 and lets it compound, and orders
only when the targets change. This script runs both on the SAME seeded synthetic daily bars and prints, per
rule, for each side: days with an order, dollars traded, final slice value, and the gap in maximum drawdown
(fixed minus compounding, in percentage points). All figures are means over the paths.

- fixed: the paper run's rule. Every day, orders = weights_to_orders(targets, held, 2000, ...) at the next
  open; the account is $100,000, so the slice's value is 2000 + the account's profit and loss.
- compounding: engine.backtest.run on a SimBroker that starts with $2,000.
Both use config/costs.yaml, the same sizing buffer and the same fills. Limits are opened (the measure is of
sizing, not of the governor). Two sets of paths: "base" (drift 0.03% a day, volatility 1% a day) and "crash"
(the same with three one-day falls of 30% inside the scored days). Each path has `--warmup` unscored bars first
so the 10-month rule has its month-ends. Synthetic bars only: no price file is read and no network is used.
It prints a table and chooses nothing; the choice is the owner's (question 6). Nothing here is sent.
"""
import argparse
import copy
import logging
import random
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.backtest import run as sim_run  # noqa: E402
from engine.broker import SimBroker, load_costs  # noqa: E402
from engine.data import ClockGate, SessionClock, build_bar  # noqa: E402
from engine.governor import load_limits  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.metrics import max_drawdown  # noqa: E402
from engine.strategies import BuyAndHold, Context, TrendSMA, weights_to_orders  # noqa: E402

logging.getLogger("engine.strategies").setLevel(logging.ERROR)   # the under-$1 skips are expected here

SEED = 1
PATHS = 20
DAYS = 250
WARMUP = 250
DRIFT = 0.0003            # 0.03% a day
VOL = 0.01                # 1% a day
CRASH = 0.30
CRASHES = 3
SLICE = 2000.0            # ADR-0024
ACCOUNT = 100_000.0       # the paper account the fixed side runs inside
START = date(2020, 1, 1)  # made-up calendar; weekdays only
CLOCK = SessionClock(use_calendar=False)
RULES = ("buyhold", "trend10")
SETS = (("base", 0), ("crash", CRASHES))


def rule(name):
    return BuyAndHold("SPY") if name == "buyhold" else TrendSMA("SPY", 10)


def _weekdays(n):
    d, out = START, []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def make_path(seed, index, days, warmup, crashes=0):
    """`warmup + days` seeded daily bars from $100. Open is the previous close. With `crashes`, that many
    distinct one-day falls of 30% land inside the scored part. Same arguments, same bars."""
    rng = random.Random(seed * 1_000_003 + index * 101 + (7 if crashes else 0))
    n = warmup + days
    hit = set(rng.sample(range(warmup + 1, n), crashes)) if crashes else set()
    px, out = 100.0, []
    for i, d in enumerate(_weekdays(n)):
        r = -CRASH if i in hit else rng.gauss(DRIFT, VOL)
        close = px * (1 + max(r, -0.9))
        out.append(build_bar("SPY", d, px, max(px, close) * 1.002, min(px, close) * 0.998, close, 1000, CLOCK))
        px = close
    return out


def _limits():
    lim = copy.deepcopy(load_limits(str(ROOT / "config" / "limits.yaml")))
    lim.pop("daily_loss_stop_pct", None)
    lim.pop("max_order_pct", None)
    lim.update(max_position_pct=100, max_order_usd=1e9, daily_loss_stop_usd=1e9,
               max_orders_per_day=1000, permanent_stop_usd=1e9)
    return lim


def _fixed(strategy, bars, broker, ledger, start, end):
    """backtest.run's loop, except the paper run's sizing: every day, to a fixed $2,000 (ADR-0024)."""
    gate = ClockGate(bars)
    dates = [b.date for b in bars]
    nxt = {d: dates[i + 1] for i, d in enumerate(dates[:-1])}
    curve, pending = [], []
    for bar in [b for b in bars if start <= b.date <= end]:
        broker.begin_session(bar)
        for order in pending:
            broker.submit(order)
        pending = []
        broker.mark_close(bar)
        curve.append(broker.equity())
        n = nxt.get(bar.date)
        ctx = Context(bar.known_at, n is not None and (n.year, n.month) != (bar.date.year, bar.date.month),
                      n is not None and n.isocalendar()[:2] != bar.date.isocalendar()[:2])
        targets = strategy.target_weights(gate.visible(bar.known_at), ctx)
        pending = weights_to_orders(targets, broker.positions(), SLICE, {"SPY": bar.close}, bar.date)
    return curve


def run_side(side, strategy, bars, start, end):
    """One path, one side. Returns days_with_order, dollars_traded, final_slice_value, max_drawdown."""
    costs, limits = load_costs(str(ROOT / "config" / "costs.yaml")), _limits()
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Ledger(str(Path(tmp) / "ledger.jsonl"))
        if side == "fixed":
            broker = SimBroker(ACCOUNT, limits, costs, ledger)
            curve = _fixed(strategy, bars, broker, ledger, start, end)
            values = [SLICE + (v - ACCOUNT) for v in curve]
        else:
            broker = SimBroker(SLICE, limits, costs, ledger)
            values = [p.equity for p in sim_run(strategy, bars, broker, ledger, start, end)]
        fills = [r["payload"] for r in ledger if r["kind"] == "fill"]
    return {"days_with_order": float(len({f["date"] for f in fills})),
            "dollars_traded": sum(float(f["qty"]) * float(f["price"]) for f in fills),
            "final_slice_value": values[-1], "max_drawdown": max_drawdown(values)}


def _mean(rows, key):
    return sum(r[key] for r in rows) / len(rows)


def measure(seed=SEED, paths=PATHS, days=DAYS, warmup=WARMUP):
    rows = []
    for set_name, crashes in SETS:
        books = [make_path(seed, i, days, warmup, crashes) for i in range(paths)]
        for name in RULES:
            res = {"fixed": [], "compounding": []}
            for bars in books:
                start, end = bars[warmup].date, bars[-1].date
                for side in res:
                    res[side].append(run_side(side, rule(name), bars, start, end))
            row = {"set": set_name, "rule": name}
            for side, rs in res.items():
                row[side] = {k: _mean(rs, k) for k in rs[0]}
            row["drawdown_gap_pp"] = 100 * (row["fixed"]["max_drawdown"] - row["compounding"]["max_drawdown"])
            rows.append(row)
    return {"seed": seed, "paths": paths, "days": days, "warmup": warmup, "rows": rows}


def render(r):
    out = [f"sizing drift: seed {r['seed']}, {r['paths']} paths of {r['days']} days (+{r['warmup']} warmup), "
           f"synthetic bars; means over the paths",
           f"{'set':6}{'rule':9}{'sizing':13}{'days with an order':>20}{'dollars traded':>16}"
           f"{'final slice value':>19}{'max drawdown':>14}{'drawdown gap':>14}"]
    for row in r["rows"]:
        for side in ("fixed", "compounding"):
            m = row[side]
            gap = f"{row['drawdown_gap_pp']:+.2f} pp" if side == "fixed" else ""
            out.append(f"{row['set']:6}{row['rule']:9}{side:13}{m['days_with_order']:>20.2f}"
                       f"{m['dollars_traded']:>16.2f}{m['final_slice_value']:>19.2f}"
                       f"{100 * m['max_drawdown']:>13.2f}%{gap:>14}")
    out.append("drawdown gap = fixed minus compounding. Nothing is chosen; question 6 is the owner's.")
    return "\n".join(out)


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--paths", type=int, default=PATHS)
    ap.add_argument("--days", type=int, default=DAYS)
    ap.add_argument("--warmup", type=int, default=WARMUP)
    return ap


def main(argv=None, out=print):
    a = build_parser().parse_args(argv)
    out(render(measure(a.seed, a.paths, a.days, a.warmup)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
