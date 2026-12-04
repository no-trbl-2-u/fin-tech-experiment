"""Daily forward simulation (ADR-0030): score candidate paper rules on days AFTER the sealed holdout.

  python3 scripts/forward_sim.py --bars-dir data/forward --out results/forward/2026-12-04.json \
      [--candidates config/candidates.yaml] [--rules config/paper_rules.yaml]

Scoring starts on FORWARD_START (2026-12-03), the first session after the holdout (2024-12-03 to
2026-12-02, ADR-0019/0030). Bars before that date are used only to warm up signals, never scored.
Each candidate starts with a fresh virtual $2,000 on FORWARD_START. Benchmark: SPY bought and
held over the same dates. Bars come from <bars-dir>/<SYMBOL>.csv (scripts/fetch_bars.py output).
Paper simulation only; no orders, no keys.
"""
import argparse
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402

from engine import paper_rules  # noqa: E402
from engine.backtest import run  # noqa: E402
from engine.broker import SimBroker, load_costs  # noqa: E402
from engine.data import load_bars_csv  # noqa: E402
from engine.governor import load_limits  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.metrics import benchmark_curve, compare  # noqa: E402

FORWARD_START = date(2026, 12, 3)
CAPITAL = 2000.0
GATE_DD = 0.75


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


def simulate(cands, bars_dir, limits, costs, bench="SPY"):
    load = {}

    def bars(sym):
        if sym not in load:
            load[sym] = load_bars_csv(str(Path(bars_dir) / f"{sym}.csv"), symbol=sym)
        return load[sym]

    b = bars(bench)
    fwd = [x.date for x in b if x.date >= FORWARD_START]
    res = {"forward_start": FORWARD_START.isoformat(), "last_date": fwd[-1].isoformat() if fwd else None,
           "days": len(fwd), "benchmark": bench, "results": []}
    if not fwd:
        return res
    for c, current in cands:
        with tempfile.TemporaryDirectory() as tmp:
            led = Ledger(Path(tmp) / "l.jsonl")
            broker = SimBroker(CAPITAL, limits, costs, led)
            curve = run(paper_rules.build({**c, "set_on": FORWARD_START, "reason": "-"}), bars(c["symbol"]),
                        broker, led, FORWARD_START, fwd[-1])
            if curve[0].date < FORWARD_START:
                raise RuntimeError("scored a date inside the holdout")
            m = compare(curve, benchmark_curve(b, [p.date for p in curve], CAPITAL))
            fills = sum(1 for r in led if r["kind"] == "fill")
            refusals = sum(1 for r in led if "refus" in r["kind"])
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
    a = ap.parse_args(argv)
    res = simulate(candidates(a.candidates, a.rules), a.bars_dir, load_limits(a.limits), load_costs(a.costs))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1, default=str))
    print(f"forward days {res['days']} (from {res['forward_start']} to {res['last_date']}); "
          f"{len(res['results'])} rules scored -> {a.out}")
    for r in res["results"]:
        print(f"  {'*' if r['current'] else ' '} {r['label']}: {r['total_return']:+.2%} vs SPY "
              f"{r['benchmark_return']:+.2%}, drop {r['max_drawdown']:.2%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
