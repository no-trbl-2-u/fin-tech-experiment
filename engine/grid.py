"""Check-in simulation grid (ADR-0020). Rules-only backtests over a grid of dials. Paper only.

See docs/specs/grid.md. Public: load_spec, tuning_end_for, expand, run_grid, verdict.

Binding choices (ADR-0019, ADR-0011):
- The grid runs ONLY on the tuning window: [window.start, tuning_end], where tuning_end is the
  last bar on or before (window.end minus holdout_years), and never after 2024-12-02 (ADR-0039: the
  bars are loaded through engine.data.load_tuning_bars, which clamps there). Bars after tuning_end are dropped
  before any strategy sees them, and every curve is re-checked; a curve touching a holdout date
  raises HoldoutError. holdout_years below 2 is refused (loosening needs a new ADR).
- Every combination is one attempt. attempt_count == len(results) == the grid size the
  experiment file states.
- Gate verdict: pass iff strategy total return >= benchmark total return AND
  max drawdown <= 0.75 * benchmark max drawdown AND (ADR-0035) CVaR95 of daily returns <= 0.75 * the
  benchmark's CVaR95 over the same dates. Labelled tuning-window only, not a pass.
- config/limits.yaml is never modified: each combo gets a variant file in a temp dir.
- Memory: one combo at a time; bars are loaded once, curves and ledgers are discarded.
- Loss basket (ADR-0035, plan/18 chunk 18.3): each result has `loss_basket` (engine.metrics.basket_report: CVaR95,
  rolling-21d CVaR95, Ulcer, worst-21d, time under water, Calmar for the strategy and the benchmark, block-bootstrap
  intervals, and `rank`, the mean rank over the six). Spec key `loss_bootstrap: {n, block, seed}` (200, 21, 0).
- Cost sweep (plan/14): each combination is run a second time at STRESS_MULTIPLIER (2) times its own costs.
  That run is a field of the result (`stressed`, `fragile`), never a combination: attempt_count and
  grid_size do not count it. It gets the same bars and the same holdout check as the first run.
- Cash at the risk-free rate (plan/18 chunk 18.11): spec key `cash_rate: <path to a date,rf file>` (off when
  absent). Every run of every combination, the doubled-cost run too, credits cash held overnight at that day's
  rate (engine.broker.SimBroker cash_rate); the benchmark is unchanged. Results then carry `cash_interest`, the
  after-tax column taxes it with realised P&L, and meta names the file. A session with no rate refuses the grid.
- Warmup: every bar in the CSV before window.start is visible to the rules (the runner steps from window.start,
  the clock gate shows all earlier bars), so a long-history spec warms its signals by starting the window after
  the first bar. Nothing after the tuning end is ever loaded.
"""
import copy
import itertools
import json
import shutil
import tempfile
from datetime import date, timedelta
from pathlib import Path

from engine.backtest import run, run_multi
from engine.broker import (COST_MODEL, STRESS_MULTIPLIER, BrokerError, SimBroker, load_costs, scale_costs,
                           stress_mark, validate_costs)
from engine.data import DataError, SessionClock, check_one_adjustment, load_rate_csv, load_tuning_bars
from engine.holdout import TUNING_END
from engine.governor import load_limits
from engine.ledger import Ledger
from engine.metrics import (after_tax_return, basket_intervals, basket_ranks, basket_report, benchmark_curve,
                            compare, loss_basket)
from engine.montecarlo import replay
from engine.regime import REGIMES
from engine.strategies import TSMOM, BuyAndHold, RegimeFilter, Rotate, TrendSMA, TrendSMAWeekly, VolTarget, periods_per_year

DD_RATIO_MAX = 0.75
CVAR_RATIO_MAX = 0.75       # ADR-0035: CVaR95 of daily returns at most 0.75 x the benchmark's, same dates
MIN_HOLDOUT_YEARS = 2
VERDICT_LABEL = "tuning-window only, not a pass"
LIMIT_DIALS = ("max_position_pct", "daily_loss_stop_pct", "risk_per_trade_pct", "max_order_pct")
DIAL_NAMES = LIMIT_DIALS + ("cost_multiplier",)
TOP_KEYS = {"calendar", "symbols", "csv", "benchmark", "window", "holdout_years", "strategies", "dials",
            "capital", "limits", "costs", "montecarlo", "loss_bootstrap", "cash_rate"}


class GridError(Exception):
    pass


class HoldoutError(GridError):
    pass


def _years_back(d, years):
    try:
        return d.replace(year=d.year - years)
    except ValueError:                      # Feb 29
        return d.replace(year=d.year - years, day=28)


def _date(x, what):
    if isinstance(x, date):
        return x
    try:
        return date.fromisoformat(str(x))
    except ValueError:
        raise GridError(f"{what}: not an ISO date: {x!r}")


def _nums(vals, name):
    if not isinstance(vals, list) or not vals:
        raise GridError(f"dial {name}: needs a non-empty list")
    for v in vals:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 or v != v:
            raise GridError(f"dial {name}: bad value {v!r}")
    if len(set(vals)) != len(vals):
        raise GridError(f"dial {name}: duplicate values")
    return list(vals)


def load_spec(path_or_dict, root=None):
    """Validate a grid spec (YAML path or dict). Returns a normalised dict. Fails closed."""
    if isinstance(path_or_dict, dict):
        raw = copy.deepcopy(path_or_dict)
    else:
        import yaml
        try:
            raw = yaml.safe_load(Path(path_or_dict).read_text(encoding="utf-8"))
        except Exception as e:
            raise GridError(f"cannot load spec: {e}")
    if not isinstance(raw, dict):
        raise GridError("spec must be a mapping")
    extra = set(raw) - TOP_KEYS
    if extra:
        raise GridError(f"unknown spec keys: {sorted(extra)}")
    symbols = raw.get("symbols")
    if not isinstance(symbols, list) or not symbols or not all(isinstance(s, str) for s in symbols):
        raise GridError("symbols: non-empty list of strings")
    csv = raw.get("csv")
    if isinstance(csv, str):
        if len(symbols) != 1:
            raise GridError("csv as a string needs exactly one symbol; use a mapping symbol -> path")
        csv = {symbols[0]: csv}
    if not isinstance(csv, dict) or any(s not in csv for s in symbols):
        raise GridError("csv: a path, or a mapping with every symbol")
    bench = raw.get("benchmark") or {"symbol": "SPY", "csv": csv.get("SPY")}
    if not isinstance(bench, dict) or not bench.get("csv") or not bench.get("symbol"):
        raise GridError("benchmark: needs symbol and csv (SPY csv is not in the csv mapping)")
    win = raw.get("window")
    if not isinstance(win, dict) or "start" not in win or "end" not in win:
        raise GridError("window: needs start and end")
    start, end = _date(win["start"], "window.start"), _date(win["end"], "window.end")
    hy = raw.get("holdout_years", MIN_HOLDOUT_YEARS)
    if isinstance(hy, bool) or not isinstance(hy, int) or hy < MIN_HOLDOUT_YEARS:
        raise GridError(f"holdout_years must be an integer >= {MIN_HOLDOUT_YEARS} (ADR-0019)")
    strategies = []
    for s in raw.get("strategies") or []:
        if not isinstance(s, dict) or s.get("name") not in ("buyhold", "trend", "trend_weekly", "tsmom", "regime"):
            raise GridError("strategies: entries are {name: buyhold}, {name: trend, months: [..]}, "
                            "{name: trend_weekly, weeks: [..]}, {name: tsmom, months: [..]} or "
                            "{name: regime, regimes: [[tag, ..], ..]}")
        vt = s.get("vol_target")
        if vt is not None and (isinstance(vt, bool) or not isinstance(vt, (int, float)) or not 0 < vt <= 2):
            raise GridError(f"{s['name']}: vol_target must be a number in (0, 2] (annualised, e.g. 0.15)")
        vs, vr = s.get("vol_step"), s.get("vol_rebalance")
        if "vol_step" in s and (vt is None or isinstance(vs, bool) or not isinstance(vs, (int, float)) or not 0 < vs <= 1):
            raise GridError(f"{s['name']}: vol_step must be a number in (0, 1] and needs vol_target (e.g. 0.5)")
        if "vol_rebalance" in s and (vt is None or vr not in ("weekly", "monthly")):
            raise GridError(f"{s['name']}: vol_rebalance must be 'weekly' or 'monthly' and needs vol_target")
        if s["name"] == "buyhold":
            out = s.get("out")                        # plan 23 23.4: the idle share rotates into this symbol
            if out is not None and (not isinstance(out, str) or out not in csv):
                raise GridError("buyhold: out must be a symbol in the csv mapping")
            strategies.append(("buyhold", None, out, vt, vs, vr))
        elif s["name"] == "regime":                   # plan/19, 19.3: each item one set of regime tags
            sets = s.get("regimes")
            if not isinstance(sets, list) or not sets or any(
                    not isinstance(g, list) or not g or len(set(g)) != len(g)
                    or any(not isinstance(x, str) or x not in REGIMES for x in g) for g in sets):
                raise GridError(f"regime: regimes must be a non-empty list of non-empty lists of distinct tags "
                                f"from {list(REGIMES)}")
            if s.get("out") is not None:
                raise GridError("regime: out is not taken")
            strategies += [("regime", tuple(sorted(g)), None, vt, vs, vr) for g in sets]
        else:
            key = "weeks" if s["name"] == "trend_weekly" else "months"
            ms = s.get(key)
            if not isinstance(ms, list) or not ms or any(isinstance(m, bool) or not isinstance(m, int) or m < 1 for m in ms):
                raise GridError(f"{s['name']}: {key} must be a non-empty list of positive integers")
            out = s.get("out")
            if out is not None and (not isinstance(out, str) or out not in csv):
                raise GridError(f"{s['name']}: out must be a symbol in the csv mapping")
            strategies += [(s["name"], m, out, vt, vs, vr) for m in ms]
    if not strategies:
        raise GridError("strategies: at least one")
    seen = set()                                      # 26.23 (D87): a repeat is refused, not counted twice
    for item in strategies:
        if item in seen:
            name, param = item[0], item[1]
            what = name if param is None else f"{name} {list(param) if isinstance(param, tuple) else param}"
            raise GridError(f"strategies: {what} is listed more than once (the same entry or the same value twice)")
        seen.add(item)
    if len(set(symbols)) != len(symbols):
        dup = sorted({s for s in symbols if symbols.count(s) > 1})
        raise GridError(f"symbols: {dup} listed more than once")
    dials = raw.get("dials") or {}
    if not isinstance(dials, dict) or set(dials) - set(DIAL_NAMES):
        raise GridError(f"dials: allowed names {DIAL_NAMES}")
    dials = {k: _nums(v, k) for k, v in dials.items()}
    if any(v <= 0 for v in dials.get("cost_multiplier", [])):
        raise GridError("cost_multiplier must be > 0")
    mc = raw.get("montecarlo")
    if mc is not None:
        if not isinstance(mc, dict) or set(mc) - {"n", "block", "seed"} or any(
                isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in mc.values()):
            raise GridError("montecarlo: {n: int, block: int, seed: int} (all optional)")
        if not 1 <= mc.get("n", 1000) <= 20000 or mc.get("block", 21) < 1:
            raise GridError("montecarlo: n must be 1..20000 and block >= 1")
        mc = {"n": mc.get("n", 1000), "block": mc.get("block", 21), "seed": mc.get("seed", 0)}
    lb = raw.get("loss_bootstrap")
    if lb is not None and (not isinstance(lb, dict) or set(lb) - {"n", "block", "seed"} or any(
            isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in lb.values())
            or lb.get("n", 1) < 1 or lb.get("block", 1) < 1):
        raise GridError("loss_bootstrap: {n: int >= 1, block: int >= 1, seed: int} (all optional)")
    lb = {"n": (lb or {}).get("n", 200), "block": (lb or {}).get("block", 21), "seed": (lb or {}).get("seed", 0)}
    base = Path(root) if root else Path.cwd()
    cash_rate = raw.get("cash_rate")
    if cash_rate is not None and (not isinstance(cash_rate, str) or not cash_rate.strip()):
        raise GridError("cash_rate: a path to a date,rf file (e.g. data/long/rf_daily.csv), or absent")
    cal = raw.get("calendar", True)
    if not isinstance(cal, bool):
        raise GridError("calendar must be true or false")
    return {"calendar": cal, "cash_rate": cash_rate, "montecarlo": mc, "loss_bootstrap": lb, "symbols": symbols, "csv": {k: str(v) for k, v in csv.items()},
            "benchmark": {"symbol": bench["symbol"], "csv": str(bench["csv"])},
            "start": start, "end": end, "holdout_years": hy, "strategies": strategies, "dials": dials,
            "capital": float(raw.get("capital", 2000.0)),
            "limits": str(raw.get("limits") or base / "config" / "limits.yaml"),
            "costs": str(raw.get("costs") or base / "config" / "costs.yaml")}


def tuning_end_for(spec, bar_dates):
    """Last bar date on or before (window.end minus holdout_years), and never after TUNING_END (2024-12-02,
    ADR-0039), whatever window.end says. Raises if no usable window."""
    cutoff = min(_years_back(spec["end"], spec["holdout_years"]), TUNING_END)
    ok = [d for d in bar_dates if spec["start"] <= d <= cutoff]
    if len(ok) < 30:
        raise GridError(f"tuning window {spec['start']}..{cutoff} has {len(ok)} sessions; need at least 30")
    return ok[-1]


def expand(spec):
    """All combinations as dicts, in a stable order. Length is the attempt count."""
    names = sorted(spec["dials"])
    combos = []
    for sym, (strat, months, out, vt, vs, vr), vals in itertools.product(
            spec["symbols"], spec["strategies"], itertools.product(*[spec["dials"][n] for n in names])):
        if out == sym:
            continue                                  # rotating into itself is not a strategy
        c = {"symbol": sym, "strategy": strat}
        if strat == "regime":
            c["regimes"] = list(months)
        elif months is not None:
            c["weeks" if strat == "trend_weekly" else "months"] = months
        if out is not None:
            c["out"] = out
        if vt is not None:
            c["vol_target"] = vt
        if vs is not None:
            c["vol_step"] = vs
        if vr is not None:
            c["vol_rebalance"] = vr
        c.update(dict(zip(names, vals)))
        combos.append(c)
    return combos


def verdict(strategy_metrics, bench_metrics):
    """ADR-0019 gate with ADR-0035's third limb, on one window. Always labelled tuning-window only.

    Both dicts need `total_return`, `max_drawdown` and `cvar95` (engine.metrics.cvar of daily returns, a positive
    loss) over the same dates. A missing CVaR95, or a benchmark CVaR95 that is not a positive loss, fails the
    limb: the gate fails closed."""
    bmdd = bench_metrics["max_drawdown"]
    ratio = strategy_metrics["max_drawdown"] / bmdd if bmdd > 0 else None
    ret_ok = strategy_metrics["total_return"] >= bench_metrics["total_return"]
    dd_ok = ratio is not None and ratio <= DD_RATIO_MAX
    cv, bcv = strategy_metrics.get("cvar95"), bench_metrics.get("cvar95")
    cvar_ratio = cv / bcv if (cv is not None and bcv is not None and bcv > 0) else None
    cvar_ok = cvar_ratio is not None and cvar_ratio <= CVAR_RATIO_MAX
    return {"dd_ratio": ratio, "return_ok": ret_ok, "drawdown_ok": dd_ok, "cvar_ratio": cvar_ratio,
            "cvar_ok": cvar_ok, "gate_pass": bool(ret_ok and dd_ok and cvar_ok), "label": VERDICT_LABEL}


def _write_variants(tmp, combo, spec, base_limits, base_costs):
    lim = copy.deepcopy(base_limits)
    for k in LIMIT_DIALS:
        if k in combo:
            lim[k] = combo[k]
    if "daily_loss_stop_pct" in combo:
        lim.pop("daily_loss_stop_usd", None)      # exactly one daily-stop key allowed
    if "max_order_pct" in combo:
        lim.pop("max_order_usd", None)            # exactly one order-cap key allowed
    # Every cost, the crypto section included (the loop this replaced left that section alone). No dial is a
    # whole 1, so the variant holds the numbers of the costs file exactly as loaded.
    cost = scale_costs(base_costs, combo.get("cost_multiplier", 1))
    import yaml
    lp, cp = Path(tmp) / "limits.yaml", Path(tmp) / "costs.yaml"
    lp.write_text(yaml.safe_dump(lim), encoding="utf-8")
    cp.write_text(yaml.safe_dump(cost), encoding="utf-8")
    return lp, cp


def _weekly_curve(curve, bcurve, ledger):
    """Dashboard drill-down: last point of each ISO week (plus the final day), with what was held.
    Holding comes from the ledger's fills: the symbol with a non-zero position, or "cash"."""
    held, fills = {}, {}
    for r in ledger:
        if r["kind"] == "fill":
            fills.setdefault(r["payload"]["date"], []).append(r["payload"])
    bench = dict(bcurve)
    out, last_week = [], None
    rows = []
    for i, p in enumerate(curve):
        for f in fills.get(p.date.isoformat(), []):
            q = held.get(f["symbol"], 0.0) + (f["qty"] if f["side"] == "buy" else -f["qty"])
            held[f["symbol"]] = q if q > 1e-9 else 0.0
        hold = "+".join(sorted(s for s, q in held.items() if q > 0)) or "cash"
        rows.append((p.date, p.equity, bench[p.date], hold))
    for i, (d, e, b, h) in enumerate(rows):
        wk = d.isocalendar()[:2]
        nxt = rows[i + 1][0].isocalendar()[:2] if i + 1 < len(rows) else None
        if nxt != wk:
            out.append([d.isoformat(), round(e, 2), round(b, 2), h])
    return out




def run_grid(spec, experiment=None, progress=None, keep_curves=False):
    """Run every combination on the tuning window. Returns the dashboard dict."""
    combos = expand(spec)
    def _ac(sym):
        return "crypto" if "/" in sym else "us_equity"     # BTC/USD style symbols are crypto
    outs = {c["out"] for c in combos if "out" in c}
    def _clock(sym):     # calendar: false -> long-history files with pre-1952 Saturdays (data/long/)
        return None if spec.get("calendar", True) else SessionClock(use_calendar=False, asset_class=_ac(sym))
    names = list(spec["symbols"]) + sorted(outs - set(spec["symbols"]))
    check_one_adjustment([spec["csv"][s] for s in names] + [spec["benchmark"]["csv"]])    # 26.19: no raw/adjusted mix
    bars_by = {s: load_tuning_bars(spec["csv"][s], symbol=s, asset_class=_ac(s), clock=_clock(s))
               for s in names}
    bench_bars = load_tuning_bars(spec["benchmark"]["csv"], symbol=spec["benchmark"]["symbol"],
                               clock=_clock(spec["benchmark"]["symbol"]))
    base_limits, base_costs = load_limits(spec["limits"]), load_costs(spec["costs"])
    rates = None
    if spec.get("cash_rate"):
        try:
            rates = load_rate_csv(spec["cash_rate"])
        except DataError as e:
            raise GridError(f"cash_rate: {e}")
    windows = {}
    for s, bars in bars_by.items():
        if s not in spec["symbols"]:
            continue
        te = tuning_end_for(spec, [b.date for b in bars])
        windows[s] = (te, tuple(b for b in bars if b.date <= te))     # holdout bars dropped here
    bench_cut = max(te for te, _ in windows.values())
    bench_bars = tuple(b for b in bench_bars if b.date <= bench_cut)
    hold_from = min(te for te, _ in windows.values())
    tax_rate = base_costs["short_term_tax_rate"]          # ADR-0025: dial default, reports only
    results, work = [], tempfile.mkdtemp(prefix="grid-")
    boot = spec.get("loss_bootstrap") or {"n": 200, "block": 21, "seed": 0}
    bench_ci = {}                                         # the benchmark's intervals, once per date range
    try:
        for i, combo in enumerate(combos):
            te, bars = windows[combo["symbol"]]
            tmp = Path(work) / "c"
            tmp.mkdir()
            lp, cp = _write_variants(tmp, combo, spec, base_limits, base_costs)
            try:
                used = load_costs(cp)                     # this combination's costs: `costs_used`
                doubled = validate_costs(scale_costs(used, STRESS_MULTIPLIER))
            except BrokerError as e:
                raise GridError(f"combo {combo}: costs cannot be used at {STRESS_MULTIPLIER}x: {e}")
            ac = _ac(combo["symbol"])
            if "out" in combo and _ac(combo["out"]) != ac:
                raise GridError("out symbol must be the same asset class as the symbol")

            def play(costs, ledger, what=""):
                """One run of this combination at `costs`: (curve, broker). The holdout check is here, so
                the doubled-cost run gets it too."""
                broker = SimBroker(spec["capital"], load_limits(lp), costs, ledger, cash_rate=rates)
                strat = (BuyAndHold(combo["symbol"]) if combo["strategy"] == "buyhold"
                         else TrendSMAWeekly(combo["symbol"], combo["weeks"]) if combo["strategy"] == "trend_weekly"
                         else TSMOM(combo["symbol"], combo["months"]) if combo["strategy"] == "tsmom"
                         else RegimeFilter(combo["symbol"], combo["regimes"]) if combo["strategy"] == "regime"
                         else TrendSMA(combo["symbol"], combo["months"]))
                if "vol_target" in combo:
                    extra = {k: combo[c] for k, c in (("step", "vol_step"), ("rebalance", "vol_rebalance")) if c in combo}
                    strat = VolTarget(strat, combo["vol_target"], periods=periods_per_year(combo["symbol"]), **extra)
                if "out" in combo:
                    strat = Rotate(strat, combo["out"])
                    out_bars = tuple(b for b in bars_by[combo["out"]] if b.date <= te)   # holdout dropped
                    curve = run_multi(strat, {combo["symbol"]: bars, combo["out"]: out_bars}, broker, ledger,
                                      spec["start"], te, asset_class=ac)
                else:
                    curve = run(strat, bars, broker, ledger, spec["start"], te, asset_class=ac)
                if ac == "crypto":
                    # Crypto trades every day; the SPY yardstick only on sessions. Compare on SPY dates.
                    bdates = {b.date for b in bench_bars}
                    curve = [p for p in curve if p.date in bdates]
                if curve[-1].date > te:
                    raise HoldoutError(f"{what}combo {combo} touched {curve[-1].date}, after tuning end {te}")
                return curve, broker

            ledger = Ledger(tmp / "ledger.jsonl")
            try:
                curve, broker = play(used, ledger)
            except BrokerError as e:
                if rates is None:
                    raise
                raise GridError(f"combo {combo}: {e}")
            dates = [p.date for p in curve]
            try:
                bcurve = benchmark_curve(bench_bars, dates, spec["capital"])
                cmp_ = compare(curve, bcurve)
            except Exception as e:
                raise GridError(f"benchmark does not cover {combo['symbol']} dates: {e}")
            s, b = cmp_["strategy"], cmp_["benchmark"]
            lb = loss_basket(curve), loss_basket(bcurve)                 # same dates: compare() checked them
            v = verdict({**s, "cvar95": lb[0]["cvar95"]}, {**b, "cvar95": lb[1]["cvar95"]})
            results.append({"combo": combo, "metrics": {
                "total_return": s["total_return"], "cagr": s["cagr"], "max_drawdown": s["max_drawdown"],
                "benchmark_total_return": b["total_return"], "benchmark_cagr": b["cagr"],
                "benchmark_max_drawdown": b["max_drawdown"],
                "start_equity": s["start_equity"], "end_equity": s["end_equity"], "dd_ratio": v["dd_ratio"],
                "return_diff": s["total_return"] - b["total_return"],
                "shortfall": max(0.0, b["total_return"] - s["total_return"]),
                "realised_pnl": broker.tax_report()["realised_pnl"],
                "after_tax_total_return": after_tax_return(s["start_equity"], s["end_equity"],
                                                           broker.tax_report()["realised_pnl"] + broker.interest,
                                                           tax_rate),
                "trades": broker.n_fills, "refusals": broker.n_refusals,
                "gate_pass": v["gate_pass"], "return_ok": v["return_ok"], "drawdown_ok": v["drawdown_ok"],
                "verdict_label": VERDICT_LABEL, "start": dates[0].isoformat(), "end": dates[-1].isoformat(),
                # the four below are new with 18.4 (ADR-0035); gate_pass now needs cvar_ok too
                "cvar95": lb[0]["cvar95"], "benchmark_cvar95": lb[1]["cvar95"], "cvar_ratio": v["cvar_ratio"],
                "cvar_ok": v["cvar_ok"]}})
            if rates is not None:
                results[-1]["metrics"]["cash_interest"] = broker.interest      # 18.11; absent when cash_rate is off
            # ADR-0035 loss basket (18.3): reported for the strategy and the benchmark, with block-bootstrap intervals.
            key = (dates[0], dates[-1], len(dates))
            if key not in bench_ci:
                bench_ci[key] = basket_intervals(bcurve, **boot)
            results[-1]["loss_basket"] = basket_report(curve, bcurve, benchmark_intervals=bench_ci[key], **boot)
            # The same combination again at the doubled costs, against the same frictionless benchmark.
            (tmp / "stressed").mkdir()
            curve2, broker2 = play(doubled, Ledger(tmp / "stressed" / "ledger.jsonl"), "the doubled-cost run of ")
            try:
                s2 = compare(curve2, bcurve)["strategy"]
            except Exception as e:
                raise GridError(f"the doubled-cost run of {combo} does not match the benchmark dates: {e}")
            results[-1]["stressed"], results[-1]["fragile"] = stress_mark(
                s["total_return"], b["total_return"], s2["total_return"], s2["max_drawdown"], b["total_return"],
                STRESS_MULTIPLIER)
            results[-1]["costs_used"] = used
            del curve2, broker2
            if spec.get("montecarlo"):
                # ADR-0028: robustness VIEW for the dashboard (tuning window only), never a gate.
                results[-1]["montecarlo"] = replay([p.equity for p in curve], [v for _, v in bcurve],
                                                   dd_ratio_max=DD_RATIO_MAX, **spec["montecarlo"])
            if keep_curves:
                results[-1]["curve"] = _weekly_curve(curve, bcurve, ledger)
            del curve, broker, ledger
            shutil.rmtree(tmp)
            if progress:
                progress(i + 1, len(combos))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    for r, rank in zip(results, basket_ranks([r["loss_basket"]["strategy"] for r in results])):
        r["loss_basket"]["rank"] = rank                   # mean rank over the six figures, 1 = best (ADR-0035)
    best = max(results, key=lambda r: (r["metrics"]["gate_pass"], r["metrics"]["total_return"]))
    extra = {"cash_rate": spec["cash_rate"]} if rates is not None else {}
    return {"meta": {**extra,"experiment": experiment, "attempt_count": len(results), "grid_size": len(combos),
                     "symbols": spec["symbols"], "window_start": spec["start"].isoformat(),
                     "window_end_full": spec["end"].isoformat(), "holdout_years": spec["holdout_years"],
                     "tuning_end": {s: te.isoformat() for s, (te, _) in windows.items()},
                     "holdout_untouched": True, "holdout_starts_after": hold_from.isoformat(),
                     "capital": spec["capital"], "gate": f"return >= benchmark AND dd_ratio <= {DD_RATIO_MAX} AND cvar_ratio <= {CVAR_RATIO_MAX}",
                     "verdict_label": VERDICT_LABEL, "cost_model": COST_MODEL, "loss_bootstrap": boot,
                     "note": "Precomputed results for the check-in dashboard. Every combination is one "
                             "attempt (ADR-0011). Verdicts are tuning-window only and are not a pass."},
            "dials": {"symbol": spec["symbols"],
                      "strategy": [("buyhold" if m is None else "regime" + "+".join(m) if n == "regime"
                                    else f"trendw{m}" if n == "trend_weekly"
                                    else f"tsmom{m}" if n == "tsmom" else f"trend{m}")
                                   + (f">{o}" if o else "") + (f"+vt{round(v * 100)}" if v else "")
                                   + (f"+step{vs * 100:g}" if vs is not None else "") + (f"+{vr}" if vr is not None else "")
                                   for n, m, o, v, vs, vr in spec["strategies"]],
                      **spec["dials"]},
            "tax_dial": {"default": tax_rate, "min": 0.0, "max": 0.5, "step": 0.01,
                         "formula": "(end_equity - rate * max(0, realised_pnl)) / start_equity - 1",
                         "note": "ADR-0025: reports only. Gate verdicts are pre-tax. Open positions untaxed."},
            "results": results,
            "best": {"by": "gate then return", "combo": best["combo"], "metrics": best["metrics"],
                     "verdict_label": VERDICT_LABEL}}
