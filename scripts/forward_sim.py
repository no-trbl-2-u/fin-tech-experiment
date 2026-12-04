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
Paper simulation only; no orders, no keys.
"""
import argparse
import json
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402

from engine import paper_rules  # noqa: E402
from engine.backtest import run  # noqa: E402
from engine.broker import SimBroker, load_costs  # noqa: E402
from engine.data import load_bars_csv  # noqa: E402
from engine.fetch import includes_dividends, meta_path  # noqa: E402
from engine.governor import load_limits  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.metrics import compare  # noqa: E402

FORWARD_START = date(2026, 12, 3)
CAPITAL = 2000.0
GATE_DD = 0.75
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
    with tempfile.TemporaryDirectory() as tmp:
        led = Ledger(Path(tmp) / "l.jsonl")
        curve = run(paper_rules.build({**rule, "set_on": FORWARD_START, "reason": "-"}), bars,
                    SimBroker(CAPITAL, limits, costs, led), led, FORWARD_START, end)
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


def simulate(cands, bars_dir, limits, costs, bench="SPY", now=None):
    now = now or datetime.now(timezone.utc)
    load, series = {}, {}

    def bars(sym):
        if sym not in load:
            series[sym] = price_series(Path(bars_dir) / f"{sym}.csv", sym)
            load[sym] = tuple(x for x in load_bars_csv(str(Path(bars_dir) / f"{sym}.csv"), symbol=sym)
                              if x.known_at <= now)       # drop today's bar before it is complete
        return load[sym]

    b = bars(bench)
    fwd = [x.date for x in b if x.date >= FORWARD_START]
    res = {"forward_start": FORWARD_START.isoformat(), "last_date": fwd[-1].isoformat() if fwd else None,
           "days": len(fwd), "benchmark": bench, "benchmark_series": series[bench], "series": series,
           "results": []}
    if not fwd:
        return res
    bcurve, _, _ = _curve({"symbol": bench, "strategy": "buyhold"}, b, fwd[-1], limits, costs)
    res["benchmark_curve"] = [[p.date.isoformat(), round(p.equity, 2)] for p in bcurve]
    for c, current in cands:
        curve, fills, refusals = _curve(c, bars(c["symbol"]), fwd[-1], limits, costs)
        m = compare(curve, [(p.date, p.equity) for p in bcurve])
        s, bm = m["strategy"], m["benchmark"]
        res["results"].append({
            "rule": c, "label": paper_rules.label(c), "current": current,
            "total_return": s["total_return"], "max_drawdown": s["max_drawdown"],
            "benchmark_return": bm["total_return"], "benchmark_max_drawdown": bm["max_drawdown"],
            "beats_return": s["total_return"] >= bm["total_return"],
            "drawdown_ok": s["max_drawdown"] <= GATE_DD * bm["max_drawdown"] if bm["max_drawdown"] else None,
            "fills": fills, "refusals": refusals,
            "curve": [[p.date.isoformat(), round(p.equity, 2)] for p in curve]})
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
              f"{r['benchmark_return']:+.2%}, drop {r['max_drawdown']:.2%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
