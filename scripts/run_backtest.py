"""Run a rules-only backtest on a daily CSV. Paper simulation only: no broker, no network.

  python3 scripts/run_backtest.py --csv data/raw/spy_daily.csv --strategy trend \
      --start 2015-01-01 --end 2022-12-31 --out results/shakedown-trend.json [--experiment 0001]

Writes <out> (metrics, config used) and <out minus .json>.ledger.jsonl (append-only log).
Refuses to overwrite either file. With --experiment ID the file docs/experiments/ID-*.md
(or ID.md) must exist and have status shakedown or counts, else it refuses to run
(CLAUDE.md: pre-registration). Without --experiment the run is labelled UNREGISTERED and
counts for nothing. Note: the experiment file is checked for existence and status only;
matching the window to the registered one is on the reader.
"""
import argparse
import importlib.util
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.backtest import run  # noqa: E402
from engine.broker import SimBroker, load_costs  # noqa: E402
from engine.data import load_bars_csv  # noqa: E402
from engine.governor import load_limits  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.metrics import benchmark_curve, compare  # noqa: E402
from engine.strategies import BuyAndHold, TrendSMA  # noqa: E402

STATUS = re.compile(r"^\s*[-*]?\s*\**status\**\s*:\**\s*`?(\w+)`?", re.I | re.M)


def find_experiment(exp_id, exp_dir):
    """Return (path, status) or raise SystemExit-worthy ValueError."""
    if not re.fullmatch(r"[0-9]{4}", exp_id or ""):
        raise ValueError("experiment id must be four digits, e.g. 0001")
    if exp_id == "0000":
        raise ValueError("0000 is the template, not an experiment")
    hits = sorted(Path(exp_dir).glob(f"{exp_id}-*.md")) + sorted(Path(exp_dir).glob(f"{exp_id}.md"))
    if not hits:
        raise ValueError(f"no experiment file for {exp_id} in {exp_dir}: write and register it first")
    m = STATUS.search(hits[0].read_text(encoding="utf-8"))
    if not m or m.group(1).lower() not in ("shakedown", "counts"):
        raise ValueError(f"{hits[0].name}: status must be shakedown or counts")
    return hits[0], m.group(1).lower()


def fmt(x, pct=True):
    return "n/a" if x is None else (f"{x * 100:8.2f}%" if pct else f"{x:12.2f}")


def table(cmp_):
    s, b, d = cmp_["strategy"], cmp_["benchmark"], cmp_["difference"]
    rows = [("Total return", "total_return"), ("CAGR", "cagr"),
            ("Max drawdown", "max_drawdown"), ("Volatility (ann.)", "volatility")]
    out = [f"{'':20}{'strategy':>12}{'benchmark':>12}{'diff':>12}"]
    for label, k in rows:
        out.append(f"{label:20}{fmt(s[k]):>12}{fmt(b[k]):>12}{fmt(d.get(k)):>12}")
    out.append(f"{'End equity':20}{s['end_equity']:12.2f}{b['end_equity']:12.2f}")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--csv", required=True)
    ap.add_argument("--strategy", required=True, choices=["buyhold", "trend"])
    ap.add_argument("--start", required=True, type=date.fromisoformat)
    ap.add_argument("--end", required=True, type=date.fromisoformat)
    ap.add_argument("--out", required=True)
    ap.add_argument("--symbol", default="SPY")
    ap.add_argument("--capital", type=float, default=2000.0, help="starting cash (default: ADR-0005 budget)")
    ap.add_argument("--months", type=int, default=10, help="trend SMA length in months")
    ap.add_argument("--experiment", default=None)
    ap.add_argument("--experiments-dir", default=str(ROOT / "docs" / "experiments"))
    ap.add_argument("--limits", default=str(ROOT / "config" / "limits.yaml"))
    ap.add_argument("--costs", default=str(ROOT / "config" / "costs.yaml"))
    a = ap.parse_args(argv)

    exp = status = None
    if a.experiment is not None:
        try:
            exp, status = find_experiment(a.experiment, a.experiments_dir)
        except ValueError as e:
            print(f"REFUSED: {e}", file=sys.stderr)
            return 2
    out = Path(a.out)
    ledger_path = out.with_name(out.stem + ".ledger.jsonl")
    for p in (out, ledger_path):
        if p.exists():
            print(f"REFUSED: {p} already exists; choose a new name", file=sys.stderr)
            return 2
    if a.start > a.end:
        print("REFUSED: start is after end", file=sys.stderr)
        return 2

    bars = load_bars_csv(a.csv, symbol=a.symbol)
    limits, costs = load_limits(a.limits), load_costs(a.costs)
    out.parent.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(ledger_path)
    broker = SimBroker(a.capital, limits, costs, ledger)
    strat = BuyAndHold(a.symbol) if a.strategy == "buyhold" else TrendSMA(a.symbol, a.months)
    curve = run(strat, bars, broker, ledger, a.start, a.end)
    dates = [p.date for p in curve]
    cmp_ = compare(curve, benchmark_curve(bars, dates, a.capital))
    counts = status == "counts"
    result = {"strategy": a.strategy, "symbol": a.symbol, "capital": a.capital,
              "start": a.start.isoformat(), "end": a.end.isoformat(),
              "experiment": a.experiment, "experiment_status": status,
              "counts_as_result": counts, "metrics": cmp_, "tax_report": broker.tax_report(),
              "fills": broker.n_fills, "refusals": broker.n_refusals,
              "session_close_source": ("exchange_calendars XNYS" if importlib.util.find_spec("exchange_calendars")
                                       else "flat 16:00 America/New_York fallback"),
              "limits_file": a.limits, "costs_file": a.costs,
              "benchmark_note": "frictionless buy-and-hold of the same CSV closes, same dates"}
    out.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")

    label = f"experiment {a.experiment} ({status})" if exp else "UNREGISTERED: counts for nothing"
    print(f"{a.strategy} on {a.symbol}, {dates[0]} to {dates[-1]}, capital {a.capital:.2f}  [{label}]")
    print(table(cmp_))
    t = result["tax_report"]
    print(f"fills {broker.n_fills}, refusals {broker.n_refusals}; realised P&L {t['realised_pnl']:.2f}, "
          f"est. tax {t['estimated_tax']:.2f} at {t['short_term_tax_rate']:.0%} (TBD-owner, not in cash)")
    if broker.n_refusals:
        print("NOTE: the governor refused orders under these limits; see the ledger.")
    print(f"wrote {out} and {ledger_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
