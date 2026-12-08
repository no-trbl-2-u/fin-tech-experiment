"""Differential test: engine backtest vs clean-room simulator.

usage: PYTHONPATH=<repo root> python3 compare.py <frozen|fixed> [series strat]
frozen = the blind build as written. fixed = the build after its own mistake M1 is fixed; set CLIP=1 OPEN_MARK=1
SELL_ROUND=1 EST_CLOSE=1 to switch the four unstated choices to the engine's (all four: 28 of 28 match).
Synthetic bars and the run's temporary files go to $SIM_OUT or the system temp folder, never into the checkout.
"""
import importlib
import json
import math
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
import os as _os, tempfile as _tf
WORK = Path(_os.environ.get("SIM_OUT") or _tf.gettempdir()) / "cleanroom"
sys.path.insert(0, str(REPO))

import gen  # noqa: E402
from engine import strategies as es  # noqa: E402
from engine.backtest import run as eng_run  # noqa: E402
from engine.broker import SimBroker, load_costs  # noqa: E402
from engine.data import load_tuning_bars  # noqa: E402
from engine.generator import sharpe as eng_sharpe  # noqa: E402
from engine.governor import load_limits  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.metrics import benchmark_curve, compute, loss_basket  # noqa: E402

TOL = 1e-6
SYM = "QQQ"
CAP = 2000.0


def load_mine(which):
    p = str(HERE / which)
    for m in ("sim", "metrics"):
        sys.modules.pop(m, None)
    sys.path.insert(0, p)
    sim = importlib.import_module("sim")
    met = importlib.import_module("metrics")
    sys.path.remove(p)
    return sim, met


STRATS = {
    "buyhold": (lambda: es.BuyAndHold(SYM), lambda s: s.BuyAndHold(SYM)),
    "trend10m": (lambda: es.TrendSMA(SYM, 10), lambda s: s.TrendSMA(SYM, 10)),
    "weekly26": (lambda: es.TrendSMAWeekly(SYM, 26), lambda s: s.TrendSMAWeekly(SYM, 26)),
    "tsmom12": (lambda: es.TSMOM(SYM, 12), lambda s: s.TSMOM(SYM, 12)),
    "hold+vt15": (lambda: es.VolTarget(es.BuyAndHold(SYM), 0.15), lambda s: s.VolTarget(s.BuyAndHold(SYM), 0.15)),
    "weekly26+vt15": (lambda: es.VolTarget(es.TrendSMAWeekly(SYM, 26), 0.15),
                      lambda s: s.VolTarget(s.TrendSMAWeekly(SYM, 26), 0.15)),
    "daily200": (lambda: es.TrendSMADaily(SYM, 200), lambda s: s.TrendSMADaily(SYM, 200)),
}


def run_engine(path, mk, limits_path, costs_path, cap=CAP):
    bars = load_tuning_bars(str(path), symbol=SYM)
    limits, costs = load_limits(limits_path), load_costs(costs_path)
    tmp = tempfile.mkdtemp(dir=WORK / "tmp")
    led = Ledger(Path(tmp) / "l.jsonl")
    br = SimBroker(cap, limits, costs, led)
    daily = []
    orig = br.mark_close

    def mark_close(bar):
        orig(bar)
        daily.append(dict(date=bar.date, cash=br.cash(), pos=dict(br.positions()), equity=br.equity()))
    br.mark_close = mark_close
    curve = eng_run(mk(), bars, br, led, bars[0].date, bars[-1].date)
    recs = [json.loads(x) for x in open(Path(tmp) / "l.jsonl")]
    fills = [r["payload"] for r in recs if r["kind"] == "fill"]
    refusals = [r["payload"] for r in recs if r["kind"] == "refusal"]
    notes = [r["payload"] for r in recs if r["kind"] == "note"]
    m = compute(curve)
    m.update(loss_basket(curve))
    m["sharpe"] = eng_sharpe([p.equity for p in curve], 252)
    bm = compute(benchmark_curve(bars, [p.date for p in curve], cap))
    return dict(daily=daily, fills=fills, refusals=refusals, notes=notes, metrics=m, bench=bm, bars=bars)


def run_mine(sim, met, path, mk, limits_path, costs_path, cap=CAP):
    import yaml
    from datetime import date
    rows = list(open(path))[1:]
    bars = []
    for ln in rows:
        d, o, h, lo, c, v = ln.strip().split(",")
        bars.append(sim.Bar(date.fromisoformat(d), float(o), float(h), float(lo), float(c), float(v)))
    costs = yaml.safe_load(open(costs_path))
    limits = yaml.safe_load(open(limits_path))
    r = sim.run(mk(sim), {SYM: bars}, cap, costs, limits)
    eq = [x["equity"] for x in r["daily"]]
    ds = [x["date"] for x in r["daily"]]
    r["metrics"] = met.compute(ds, eq)
    bc = met.benchmark_curve([b.close for b in bars], cap)
    r["bench"] = met.compute(ds, bc)
    return r


def close(a, b, tol=TOL):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol * max(abs(a), abs(b), 1e-3)


def diff(e, m):
    """First day of difference in daily state; fill diffs; metric diffs."""
    first = None
    for de, dm in zip(e["daily"], m["daily"]):
        pe, pm = de["pos"].get(SYM, 0.0), dm["pos"].get(SYM, 0.0)
        if not (close(de["cash"], dm["cash"]) and close(pe, pm) and close(de["equity"], dm["equity"])):
            first = (de["date"], dict(cash=(de["cash"], dm["cash"]), pos=(pe, pm), eq=(de["equity"], dm["equity"])))
            break
    fd = None
    for i in range(max(len(e["fills"]), len(m["fills"]))):
        fe = e["fills"][i] if i < len(e["fills"]) else None
        fm = m["fills"][i] if i < len(m["fills"]) else None
        if fe is None or fm is None or fe["date"] != fm["date"].isoformat() or fe["side"] != fm["side"] or not all(
                close(fe[k], fm[k]) for k in ("qty", "price", "fee")):
            fd = (i, fe, fm)
            break
    keys = ["total_return", "cagr", "volatility", "sharpe", "max_drawdown", "cvar95", "cvar95_21d", "ulcer",
            "worst_21d", "time_under_water", "calmar"]
    md = {k: (e["metrics"][k], m["metrics"][k]) for k in keys if not close(e["metrics"][k], m["metrics"][k])}
    bd = {k: (e["bench"][k], m["bench"][k]) for k in ("total_return", "cagr", "volatility", "max_drawdown")
          if not close(e["bench"][k], m["bench"][k])}
    return first, fd, md, bd


def main():
    which = sys.argv[1]
    (WORK / "tmp").mkdir(parents=True, exist_ok=True)
    sim, met = load_mine(which)
    paths = gen.write_all()
    lim = str(REPO / "config/limits.yaml")
    cst = str(REPO / "config/costs.yaml")
    out = {}
    only = sys.argv[2:4] if len(sys.argv) > 3 else None
    for sname, p in paths.items():
        for kname, (mke, mkm) in STRATS.items():
            if only and (sname, kname) != tuple(only):
                continue
            e = run_engine(p, mke, lim, cst)
            m = run_mine(sim, met, p, mkm, lim, cst)
            first, fd, md, bd = diff(e, m)
            ok = not (first or fd or md or bd)
            fe = e["metrics"]["end_equity"]
            fm = m["daily"][-1]["equity"]
            out[(sname, kname)] = dict(ok=ok, first=first, fill=fd, metrics=md, bench=bd,
                                       eng_end=fe, mine_end=fm, eng_sh=e["metrics"]["sharpe"],
                                       mine_sh=m["metrics"]["sharpe"], nfe=len(e["fills"]), nfm=len(m["fills"]),
                                       eref=[(r["sim_date"], r["source"], r["reasons"]) for r in e["refusals"]],
                                       mref=[(str(x[0]), x[1], x[2]) for x in m["refusals"]],
                                       enotes=[n for n in e["notes"] if "clipped_buy" in n])
            st = "MATCH" if ok else "DIFF"
            print(f"{sname:10} {kname:14} {st:5} fills e/m {len(e['fills'])}/{len(m['fills'])} "
                  f"end e/m {fe:.6f}/{fm:.6f} sharpe e/m {e['metrics']['sharpe']}/{m['metrics']['sharpe']} "
                  f"first={first[0] if first else None}")
            if not ok and only:
                print("  first:", first)
                print("  fill:", fd)
                print("  metrics:", md)
                print("  bench:", bd)
                print("  eng refusals:", out[(sname, kname)]["eref"][:5])
                print("  mine refusals:", out[(sname, kname)]["mref"][:5])
                print("  eng clip notes:", out[(sname, kname)]["enotes"][:3])
    return out


if __name__ == "__main__":
    main()
