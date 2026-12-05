"""Daily forward simulation (ADR-0030): score candidate paper rules on days AFTER the sealed holdout.

  python3 scripts/forward_sim.py --bars-dir data/forward --out results/forward/2026-12-04.json \
      [--candidates config/candidates.yaml] [--rules config/paper_rules.yaml]

Scoring starts on FORWARD_START (2026-12-03), the first session after the holdout (2024-12-03 to
2026-12-02, ADR-0019/0030). Bars before that date are used only to warm up signals, never scored.
Each candidate starts with a fresh virtual $2,000 on FORWARD_START. Benchmark: the rule
"SPY hold" run through the same engine (same next-open fill and costs), so every rule and the
benchmark start the same way. Bars not yet complete at run time (known_at after now) are dropped. Bars come from <bars-dir>/<SYMBOL>.csv (scripts/fetch_bars.py output).
The output names the price series of every symbol loaded (`series`, and `benchmark_series` for the
benchmark): feed, adjustment and whether that adjustment counts dividends in, read from the
<SYMBOL>.meta.json that fetch_bars.py writes beside each CSV. No readable meta: "unknown", never true.
Baselines (plan/15): the fixed list in engine/baselines.py is scored with the same capital, limits and
costs and written to a top-level `baselines` list, apart from `results`. It is the same whatever
--candidates and --rules hold, and no flag changes it. Each entry has `status`: "ran", "no bars" (a
symbol's file is missing, unreadable or too short; `reason` says which) or "not built". A baseline
that cannot run never stops the candidates from being scored. Contract: docs/specs/loop-log.md.
Opens (plan/14): a top-level `opens`, just before `baselines`: for each symbol loaded, [date, open] for
each of its forward days, from the bars already loaded. scripts/sim_gap.py reads it.
Cost sweep (plan/14): each result has `stressed`, the same rule run again at STRESS_MULTIPLIER (2) times the
costs and compared with the benchmark run again at those costs, and `fragile`: true when the rule beats the
benchmark's return at the base costs and not at the doubled ones, false when at both, null when not at the
base costs. Top level, just before `opens`: `costs_used` (the costs as loaded) and `cost_model`
(engine.broker.COST_MODEL). The baselines are not run at doubled costs. Every older field is as it was.
Paper simulation only; no orders, no keys.
"""
import argparse
import copy
import json
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402

from engine import baselines, paper_rules  # noqa: E402
from engine.backtest import run  # noqa: E402
from engine.broker import COST_MODEL, SimBroker, load_costs, scale_costs  # noqa: E402
from engine.data import DataError, load_bars_csv  # noqa: E402
from engine.fetch import includes_dividends, meta_path  # noqa: E402
from engine.governor import load_limits  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.metrics import compare  # noqa: E402

FORWARD_START = date(2026, 12, 3)
CAPITAL = 2000.0
GATE_DD = 0.75
STRESS_MULTIPLIER = 2       # the second run of each rule and of the benchmark: this many times the costs
UNKNOWN = "unknown"


def candidates(path, rules_path):
    out = []
    cur = paper_rules.load(rules_path) if rules_path else None
    if cur:
        out.append(({k: v for k, v in cur.items() if k not in ("set_on", "set_by", "reason")}, True))
    for c in yaml.safe_load(Path(path).read_text()) or []:
        paper_rules.check({**c, "set_on": FORWARD_START, "reason": "candidate"})
        if not any(c == o for o, _ in out):
            out.append((c, False))
    return out


def _curve(rule, bars, end, limits, costs):
    return _run(paper_rules.build({**rule, "set_on": FORWARD_START, "reason": "-"}), bars, end, limits, costs)


def _run(strategy, bars, end, limits, costs):
    """One strategy from FORWARD_START to `end` on a fresh CAPITAL: (curve, fills, refusals)."""
    with tempfile.TemporaryDirectory() as tmp:
        led = Ledger(Path(tmp) / "l.jsonl")
        curve = run(strategy, bars, SimBroker(CAPITAL, limits, costs, led), led, FORWARD_START, end)
        if curve[0].date < FORWARD_START:
            raise RuntimeError("scored a date inside the holdout")
        return curve, sum(1 for r in led if r["kind"] == "fill"), sum(1 for r in led if "refus" in r["kind"])


def price_series(csv_path, sym):
    """Which price series a bars file holds, from the meta JSON engine.fetch.write_bars wrote beside it.

    {"symbol", "feed", "adjustment", "dividends"}. `dividends` is True or False for an adjustment
    fetch_bars.py takes, and None with adjustment "unknown" when the meta file is missing, is not
    JSON, describes another symbol or a crypto fetch (no adjustment applies there), or names no
    such adjustment. Unknown is never reported as True.
    """
    out = {"symbol": sym, "feed": UNKNOWN, "adjustment": UNKNOWN, "dividends": None}
    try:
        meta = json.loads(Path(meta_path(csv_path)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return out
    if not isinstance(meta, dict) or meta.get("symbol") != sym or meta.get("asset_class", "us_equity") != "us_equity":
        return out
    div = includes_dividends(meta.get("adjustment"))
    if div is None:
        return out
    feed = meta.get("feed")
    return {**out, "feed": feed if isinstance(feed, str) and feed else UNKNOWN,
            "adjustment": meta["adjustment"], "dividends": div}


def score_baselines(read, bcurve, limits, costs):
    """The forward file's `baselines` list: every entry of engine.baselines.BASELINES, in its order.

    `read(sym)` gives a symbol's completed bars; `bcurve` is the benchmark's curve, or None when there
    are no forward days. Nothing here reads the candidates or the rules file. An entry that ran has
    total_return, max_drawdown, fills, refusals and curve; any other has `reason` instead.
    """
    out = []
    for b in baselines.BASELINES:
        row = {"id": b.id, "label": b.label, "symbols": list(b.symbols), "parameters": dict(b.parameters)}
        out.append(row)
        if not b.built:
            row.update(status="not built", reason="its strategy has not shipped yet")
            continue
        if not bcurve:
            row.update(status="no bars", reason="no forward days yet")
            continue
        # Chunk 15.3 adds the several-symbol and crypto paths; both built baselines are one US equity symbol.
        sym = b.symbols[0]
        try:
            mine = read(sym)
        except (OSError, DataError, ValueError) as e:
            what = "no bars file" if isinstance(e, FileNotFoundError) else f"bars file not readable ({type(e).__name__})"
            row.update(status="no bars", reason=f"{sym}: {what}")
            continue
        gap = baselines.history_gap(b.id, mine, FORWARD_START)
        if gap is None and [x.date for x in mine if x.date >= FORWARD_START] != [p.date for p in bcurve]:
            gap = f"{sym}: its forward dates are not the benchmark's"
        if gap:
            row.update(status="no bars", reason=gap)
            continue
        curve, fills, refusals = _run(baselines.build(b.id), mine, bcurve[-1].date, limits, costs)
        m = compare(curve, [(p.date, p.equity) for p in bcurve])["strategy"]
        row.update(status="ran", total_return=m["total_return"], max_drawdown=m["max_drawdown"], fills=fills,
                   refusals=refusals, curve=[[p.date.isoformat(), round(p.equity, 2)] for p in curve])
    return out


def forward_opens(load):
    """The forward file's `opens`: {symbol: [[date, open], ...]} for each symbol in `load`, its forward days only."""
    return {sym: [[x.date.isoformat(), float(x.open)] for x in bars if x.date >= FORWARD_START]
            for sym, bars in load.items()}


def simulate(cands, bars_dir, limits, costs, bench="SPY", now=None):
    now = now or datetime.now(timezone.utc)
    load, series = {}, {}

    def read(sym):                                        # a baseline's bars: loaded, never added to `series`
        if sym not in load:
            load[sym] = tuple(x for x in load_bars_csv(str(Path(bars_dir) / f"{sym}.csv"), symbol=sym)
                              if x.known_at <= now)       # drop today's bar before it is complete
        return load[sym]

    def bars(sym):
        if sym not in series:
            series[sym] = price_series(Path(bars_dir) / f"{sym}.csv", sym)
        return read(sym)

    used = copy.deepcopy(costs)                           # the costs as loaded, for `costs_used`
    b = bars(bench)
    fwd = [x.date for x in b if x.date >= FORWARD_START]
    res = {"forward_start": FORWARD_START.isoformat(), "last_date": fwd[-1].isoformat() if fwd else None,
           "days": len(fwd), "benchmark": bench, "benchmark_series": series[bench], "series": series,
           "results": []}
    if not fwd:
        rows = score_baselines(read, None, limits, costs)
        res["costs_used"], res["cost_model"] = used, COST_MODEL
        res["opens"], res["baselines"] = forward_opens(load), rows
        return res
    bcurve, _, _ = _curve({"symbol": bench, "strategy": "buyhold"}, b, fwd[-1], limits, costs)
    res["benchmark_curve"] = [[p.date.isoformat(), round(p.equity, 2)] for p in bcurve]
    doubled = scale_costs(costs, STRESS_MULTIPLIER)
    bcurve2, _, _ = _curve({"symbol": bench, "strategy": "buyhold"}, b, fwd[-1], limits, doubled)
    for c, current in cands:
        curve, fills, refusals = _curve(c, bars(c["symbol"]), fwd[-1], limits, costs)
        m = compare(curve, [(p.date, p.equity) for p in bcurve])
        s, bm = m["strategy"], m["benchmark"]
        curve2, _, _ = _curve(c, bars(c["symbol"]), fwd[-1], limits, doubled)
        m2 = compare(curve2, [(p.date, p.equity) for p in bcurve2])
        beats = s["total_return"] >= bm["total_return"]
        beats2 = m2["strategy"]["total_return"] >= m2["benchmark"]["total_return"]      # the same rule as `beats`
        res["results"].append({
            "rule": c, "label": paper_rules.label(c), "current": current,
            "total_return": s["total_return"], "max_drawdown": s["max_drawdown"],
            "benchmark_return": bm["total_return"], "benchmark_max_drawdown": bm["max_drawdown"],
            "beats_return": s["total_return"] >= bm["total_return"],
            "drawdown_ok": s["max_drawdown"] <= GATE_DD * bm["max_drawdown"] if bm["max_drawdown"] else None,
            "fills": fills, "refusals": refusals,
            "curve": [[p.date.isoformat(), round(p.equity, 2)] for p in curve],
            # the two below are new with the cost sweep; every key above is as it was
            "stressed": {"cost_multiplier": STRESS_MULTIPLIER, "total_return": m2["strategy"]["total_return"],
                         "max_drawdown": m2["strategy"]["max_drawdown"],
                         "benchmark_return": m2["benchmark"]["total_return"], "beats_return": beats2},
            "fragile": (not beats2) if beats else None})
    rows = score_baselines(read, bcurve, limits, costs)                 # at the base costs only
    res["costs_used"], res["cost_model"] = used, COST_MODEL
    res["opens"], res["baselines"] = forward_opens(load), rows          # last two: every field above is as before
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bars-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--candidates", default=str(ROOT / "config" / "candidates.yaml"))
    ap.add_argument("--rules", default=str(ROOT / "config" / "paper_rules.yaml"))
    ap.add_argument("--limits", default=str(ROOT / "config" / "limits.yaml"))
    ap.add_argument("--costs", default=str(ROOT / "config" / "costs.yaml"))
    ap.add_argument("--now", type=datetime.fromisoformat, help="replay as of this UTC time (default: now)")
    a = ap.parse_args(argv)
    now = a.now.replace(tzinfo=timezone.utc) if a.now and a.now.tzinfo is None else a.now
    res = simulate(candidates(a.candidates, a.rules), a.bars_dir, load_limits(a.limits), load_costs(a.costs),
                   now=now)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1, default=str))
    print(f"forward days {res['days']} (from {res['forward_start']} to {res['last_date']}); "
          f"{len(res['results'])} rules scored -> {a.out}")
    bs = res["benchmark_series"]
    print(f"benchmark {bs['symbol']}: feed {bs['feed']}, adjustment {bs['adjustment']}, "
          f"dividends {({True: 'yes', False: 'no'}).get(bs['dividends'], 'unknown')}")
    for r in res["results"]:
        print(f"  {'*' if r['current'] else ' '} {r['label']}: {r['total_return']:+.2%} vs SPY "
              f"{r['benchmark_return']:+.2%}, drop {r['max_drawdown']:.2%}; at {r['stressed']['cost_multiplier']}x "
              f"costs {r['stressed']['total_return']:+.2%} vs SPY {r['stressed']['benchmark_return']:+.2%}"
              + (" FRAGILE" if r["fragile"] else ""))
    for b in res["baselines"]:
        print(f"    baseline {b['label']}: " + (f"{b['total_return']:+.2%}, drop {b['max_drawdown']:.2%}"
                                                if b["status"] == "ran" else f"{b['status']} ({b['reason']})"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
