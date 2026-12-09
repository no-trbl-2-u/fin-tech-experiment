"""Run a rules-only backtest on a daily CSV. Paper simulation only: no broker, no network.

  python3 scripts/run_backtest.py --csv data/raw/spy_daily.csv --strategy trend \
      --start 2015-01-01 --end 2022-12-31 --out results/shakedown-trend.json [--experiment 0001]

Writes <out> (metrics, config used) and <out minus .json>.ledger.jsonl (append-only log).
Refuses to overwrite either file. With --experiment ID the file docs/experiments/ID-*.md
(or ID.md) must exist and have status shakedown or counts, else it refuses to run
(CLAUDE.md: pre-registration). Without --experiment the run is labelled UNREGISTERED and
counts for nothing. Note: the experiment file is checked for existence and status only;
matching the window to the registered one is on the reader.
Cost sweep (plan/14): the same rule is run a second time at STRESS_MULTIPLIER (2) times the costs, on a
ledger that is thrown away. The result gains `stressed` (that run's total return and max drawdown against
the same frictionless benchmark) and `fragile`: true when the rule beats the benchmark's return at the base
costs and not at the doubled ones, false when at both, null when not at the base costs. It also names the
costs it used: `costs_used` (the costs file as loaded) and `cost_model` (engine.broker.COST_MODEL). Every
older field is as it was. Contract: docs/specs/backtest-metrics.md.
Pins (18.9): `engine_commit`, `engine_dirty`, `limits_version` and `data_sha256` (engine/provenance.py).
Loss basket (ADR-0035, 18.3): `loss_basket` (engine.metrics.basket_report), reported, never a gate here.
Trial registry (26.9): --trials <log/trials.jsonl> adds one line for the run (engine.trials.from_backtest), before
the result file is written; a failed append is exit 2 with no result file and no ledger. Without it nothing is written.
Sealed holdout (ADR-0039): --end after 2024-12-02 is refused, and the bars are read through
engine.data.load_tuning_bars, which never returns a later bar and refuses the sealed file.
"""
import argparse
import copy
import importlib.util
import json
import re
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.backtest import run  # noqa: E402
from engine.broker import (COST_MODEL, STRESS_MULTIPLIER, SimBroker, load_costs, scale_costs,  # noqa: E402
                           stress_mark, validate_costs)
from engine.data import load_tuning_bars  # noqa: E402
from engine.holdout import TUNING_END  # noqa: E402
from engine.governor import load_limits  # noqa: E402
from engine.ledger import HEAD_SUFFIX, Ledger  # noqa: E402
from engine.provenance import pins  # noqa: E402
from engine.metrics import basket_report, benchmark_curve, compare  # noqa: E402
from engine.strategies import BuyAndHold, TrendSMA  # noqa: E402
from engine import trials  # noqa: E402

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
    ap.add_argument("--symbol", default=None, help="default SPY (us_equity) or BTC/USD (crypto)")
    ap.add_argument("--asset-class", default="us_equity", choices=["us_equity", "crypto"],
                    help="crypto = 24/7 daily bars known at 00:00 UTC next day, crypto costs")
    ap.add_argument("--whole-shares", action="store_true",
                    help="back-compat: whole-share sizing (default is fractional, ADR-0023 D12)")
    ap.add_argument("--capital", type=float, default=2000.0, help="starting cash (default: ADR-0005 budget)")
    ap.add_argument("--months", type=int, default=10, help="trend SMA length in months")
    ap.add_argument("--experiment", default=None)
    ap.add_argument("--experiments-dir", default=str(ROOT / "docs" / "experiments"))
    ap.add_argument("--limits", default=str(ROOT / "config" / "limits.yaml"))
    ap.add_argument("--costs", default=str(ROOT / "config" / "costs.yaml"))
    ap.add_argument("--trials", help="optional: the trial registry (log/trials.jsonl, plan/18); one line for this "
                                     "run is added to it before the result file is written (26.9)")
    a = ap.parse_args(argv)
    a.symbol = a.symbol or ("BTC/USD" if a.asset_class == "crypto" else "SPY")
    if a.asset_class == "crypto" and a.whole_shares:
        print("REFUSED: crypto is always fractional; drop --whole-shares", file=sys.stderr)
        return 2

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
    if a.trials:
        try:
            trials.read(a.trials)                       # a registry that cannot be read stops the run before it starts
        except (ValueError, OSError) as e:
            print(f"REFUSED: trial registry: {e}", file=sys.stderr)
            return 2
    if a.start > a.end:
        print("REFUSED: start is after end", file=sys.stderr)
        return 2
    if a.end > TUNING_END:
        print(f"REFUSED: end {a.end} is after {TUNING_END}; the holdout (2024-12-03 to 2026-12-02) is sealed "
              "(ADR-0039) and a backtest never runs past it", file=sys.stderr)
        return 2

    bars = load_tuning_bars(a.csv, symbol=a.symbol, asset_class=a.asset_class)   # clamped at TUNING_END
    limits, costs = load_limits(a.limits), load_costs(a.costs)
    costs_used = copy.deepcopy(costs)                     # the costs as loaded, for `costs_used`
    doubled = validate_costs(scale_costs(costs, STRESS_MULTIPLIER))     # refused here, before anything is written
    out.parent.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(ledger_path)
    broker = SimBroker(a.capital, limits, costs, ledger, fractional=not a.whole_shares)
    strat = BuyAndHold(a.symbol) if a.strategy == "buyhold" else TrendSMA(a.symbol, a.months)
    curve = run(strat, bars, broker, ledger, a.start, a.end, asset_class=a.asset_class,
                fractional=not a.whole_shares)
    dates = [p.date for p in curve]
    ppy = 365 if a.asset_class == "crypto" else 252
    bcurve = benchmark_curve(bars, dates, a.capital)
    cmp_ = compare(curve, bcurve, periods_per_year=ppy)
    basket = basket_report(curve, bcurve, periods_per_year=ppy)          # ADR-0035 (18.3): reported, not gated
    # The same rule again at the doubled costs. Its ledger is thrown away: the one beside the result is the base run's.
    with tempfile.TemporaryDirectory() as tmp:
        led2 = Ledger(Path(tmp) / "stressed.ledger.jsonl")
        strat2 = BuyAndHold(a.symbol) if a.strategy == "buyhold" else TrendSMA(a.symbol, a.months)
        curve2 = run(strat2, bars, SimBroker(a.capital, load_limits(a.limits), doubled, led2, fractional=not a.whole_shares),
                     led2, a.start, a.end, asset_class=a.asset_class, fractional=not a.whole_shares)
        del led2
    cmp2 = compare(curve2, benchmark_curve(bars, [p.date for p in curve2], a.capital),
                   periods_per_year=365 if a.asset_class == "crypto" else 252)
    stressed, fragile = stress_mark(cmp_["strategy"]["total_return"], cmp_["benchmark"]["total_return"],
                                    cmp2["strategy"]["total_return"], cmp2["strategy"]["max_drawdown"],
                                    cmp2["benchmark"]["total_return"], STRESS_MULTIPLIER)
    counts = status == "counts"
    result = {"strategy": a.strategy, "symbol": a.symbol, "asset_class": a.asset_class,
              "fractional": not a.whole_shares, "capital": a.capital,
              "start": a.start.isoformat(), "end": a.end.isoformat(),
              "experiment": a.experiment, "experiment_status": status,
              "counts_as_result": counts, "metrics": cmp_, "tax_report": broker.tax_report(),
              "fills": broker.n_fills, "refusals": broker.n_refusals,
              "session_close_source": ("24/7, bar known at 00:00 UTC of the next day" if a.asset_class == "crypto"
                                       else "exchange_calendars XNYS" if importlib.util.find_spec("exchange_calendars")
                                       else "flat 16:00 America/New_York fallback"),
              "limits_file": a.limits, "costs_file": a.costs,
              "benchmark_note": "frictionless buy-and-hold of the same CSV closes, same dates",
              # the four below are new with the cost sweep (plan/14); every key above is as it was
              "stressed": stressed, "fragile": fragile, "costs_used": costs_used, "cost_model": COST_MODEL,
              "loss_basket": basket,                          # new with 18.3
              **pins([a.csv], a.limits)}                      # new with 18.9: engine_commit, limits_version, ...
    if a.strategy == "trend":
        result["months"] = a.months                     # 24.23: the look-back is part of the rule the registry keys on
    if a.trials:
        # 26.9 (D78): the try is counted first. If the append fails there is no result file and no ledger of this run,
        # so the same --out works again; if the write fails after it, the rerun adds 0 (identity).
        try:
            added = trials.append(a.trials, trials.from_backtest(result))
        except (ValueError, OSError) as e:
            for p in (ledger_path, Path(str(ledger_path) + HEAD_SUFFIX)):
                if p.exists():
                    p.unlink()
            print(f"REFUSED: trial registry not written, so no result file: {e}", file=sys.stderr)
            return 2
        print(f"trial registry: {len(added)} line{'' if len(added) == 1 else 's'} added -> {a.trials}")
    out.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")

    label = f"experiment {a.experiment} ({status})" if exp else "UNREGISTERED: counts for nothing"
    print(f"{a.strategy} on {a.symbol}, {dates[0]} to {dates[-1]}, capital {a.capital:.2f}  [{label}]")
    print(table(cmp_))
    print(f"at {stressed['cost_multiplier']}x costs: total return {stressed['total_return']:+.2%} vs benchmark "
          f"{stressed['benchmark_return']:+.2%}" + (" FRAGILE" if fragile else ""))
    lb = basket["strategy"]
    print(f"loss spikes: CVaR95 {lb['cvar95']:.2%} (SPY {basket['benchmark']['cvar95']:.2%}), Ulcer {lb['ulcer']:.3f}, "
          f"longest under water {lb['time_under_water']} sessions")
    t = result["tax_report"]
    print(f"fills {broker.n_fills}, refusals {broker.n_refusals}; realised P&L {t['realised_pnl']:.2f}, "
          f"est. tax {t['estimated_tax']:.2f} at {t['short_term_tax_rate']:.0%} (a flat rate; read from config/tax.yaml once the owner creates it, chunk 14.6; not in cash)")
    if broker.n_refusals:
        print("NOTE: the governor refused orders under these limits; see the ledger.")
    print(f"wrote {out} and {ledger_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
