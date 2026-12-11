"""The scorer of the crypto range-breakout test (spec 36, chunk 36.6, A8, D?cdt-yardstick, D?cdt-attempts).

Pure code: the replay's runs in, a verdict out. It reads no file but the attempt list when asked to count it (and the stored
5-minute bar files when asked for BTC held), and writes nothing. It calls `engine.grid.verdict` (through the stock scorer's
`_read`), `engine.metrics`, `engine.overfit.dsr_of` and the stock scorer's bootstrap and SPY-curve helpers unchanged.

`score.score_experiment` itself takes whole-share runs on New York sessions, so a crypto run is scored here with the same
steps (D?cdt-scorer-copy): a curve on the dates of the SPY file with the same starting money, `grid.verdict` at 1x and 2x costs
at 0.5% risk, the Deflated Sharpe at 1x with N the lines on the intraday list, a version that made no trade or whose figure
cannot be computed fails.

A run is a dict (one version, one scope, one cost multiplier, one risk setting):
  version, rule      the version's name and its dials (`rule()` builds them)
  scope              "all" (every eligible coin; the gated one) or "btc_eth" (BTC/USD and ETH/USD only; beside, never gates)
  settings, costs    `crypto_sim.CryptoSettings`, `crypto_sim.CryptoCosts`
  baseline           the first SPY date: both curves start with the account size on it; no trade may fall on or before it
  dates              the SPY dates after the baseline, ascending, as in `data/verified/spy_daily.csv` inside the window
  trades             one dict per executed trade: date (its UTC day), symbol, shares (units), trade (`sim.Trade`), equity
  skips              counts: `sim.tally`, `crypto_sim.tally_orders` and the run's own `daily_stop` and `halt`
  max_position_pct   the limit the sizing was cut to
  marks              optional [(date, equity)] 5-minute marks of the pot

The pot's equity is read at the end of each SPY date's UTC day. A day with no SPY date (a weekend) adds its profit or loss to
the next SPY date's return. A trade after the last SPY date is refused (the window ends on a SPY date).

36.7 adds the report (`build_report`, `report_lines`): every figure the entry lists beside the gate, the survivorship statement
and the measured-spread line, from the scored experiment plus what the run script knows (the eligible coins a day, the coins ever
eligible and now inactive, the past-quote sample). It writes nothing; the run script writes the file.

BTC/USD held on the same dates is the second line, `held_line`: reported with its return, largest drop and CVaR95, never part
of the pass mark.
"""
import math
import statistics
from bisect import bisect_left
from decimal import Decimal
from pathlib import Path

from engine import metrics, overfit
from engine.intraday import attempts, crypto_intake, crypto_sim, crypto_universe, score, sim

RUN = "I-0002"
GATE_RISK = score.GATE_RISK
DSR_BAR = score.DSR_BAR
GATE_MULTIPLIERS = crypto_sim.GATE_MULTIPLIERS
SCOPES = ("all", "btc_eth")
HELD_SYMBOL = "BTC/USD"
BETA_COINS = ("BTC/USD", "ETH/USD")
SKIP_KEYS = sim.SKIPS + crypto_sim.ORDER_SKIPS + score.RUN_SKIPS


class ScoreError(score.ScoreError):
    """A run or input the crypto scorer refuses. Nothing is scored."""


def rule(range_minutes, target_r, multiplier):
    """The `rule` of a version's attempt line: its dials, the cost multiplier and the asset class."""
    return {"range_minutes": range_minutes, "target_r": target_r, "cost_multiplier": multiplier, "asset_class": "crypto"}


# ---- curves ---------------------------------------------------------------------------------------------------

def _trade_pnl(rec, costs):
    return crypto_sim.trade_pnl(rec, costs)


def _check_run(run):
    for k in ("version", "scope", "rule", "settings", "costs", "baseline", "dates", "trades", "skips"):
        if k not in run:
            raise ScoreError(f"run: {k} is missing")
    if run["scope"] not in SCOPES:
        raise ScoreError(f"run: scope must be one of {SCOPES}, not {run['scope']!r}")
    dates = run["dates"]
    if not dates or dates[0] <= run["baseline"] or any(b <= a for a, b in zip(dates, dates[1:])):
        raise ScoreError("dates must be ascending SPY dates, all after the baseline")
    for rec in run["trades"]:
        q = rec["shares"]
        if isinstance(q, bool) or not isinstance(q, (int, Decimal, float)) or not q > 0 or not math.isfinite(q):
            raise ScoreError("trade: quantity must be a positive number")
        if rec["date"] <= run["baseline"]:
            raise ScoreError(f"trade on {rec['date']} is not after the baseline {run['baseline']}")
        if rec["date"] > dates[-1]:
            raise ScoreError(f"trade on {rec['date']} is after the last SPY date {dates[-1]}")


def _curve(run):
    """The pot's equity at the end of each SPY date's UTC day, baseline first. A trade lands on the first SPY date on or
    after its UTC day, so a weekend's P&L is in the next SPY date's return. Cash earns nothing (as D122)."""
    dates = run["dates"]
    pnl = {d: Decimal(0) for d in dates}
    for rec in run["trades"]:
        pnl[dates[bisect_left(dates, rec["date"])]] += _trade_pnl(rec, run["costs"])[0]
    eq, out = run["settings"].account_size, [(run["baseline"], float(run["settings"].account_size))]
    for d in dates:
        eq = eq + pnl[d]
        out.append((d, float(eq)))
    return out


def _figures(run, curve, bcurve):
    rows = [_trade_pnl(r, run["costs"]) for r in run["trades"]]
    n = len(rows)
    outcomes = {o: sum(1 for r in run["trades"] if r["trade"].outcome == o) for o in sim.OUTCOMES}
    rs = [r[4] for r in rows if r[4] is not None]
    gp = sum((r[1] for r in rows if r[1] > 0), Decimal(0))
    net = float(sum((r[0] for r in rows), Decimal(0)))
    cost_r = []                                     # each trade's costs in units of its risk (units x (entry - stop))
    for rec, r in zip(run["trades"], rows):
        risk = sim._dec(rec["trade"].entry) - sim._dec(rec["trade"].stop)
        if risk > 0 and r[3] > 0:
            cost_r.append(float(r[2] / (_trade_units(rec) * risk)))
    halt = run.get("halt_date")
    return {
        "trades": n, "outcomes": outcomes,
        "win_rate": (sum(1 for r in rows if r[0] > 0) / n) if n else None,
        "avg_r": float(sum(rs) / len(rs)) if rs else None,
        "avg_r_interval_90": score._bootstrap([float(x) for x in rs]),
        "net_pnl_usd": net,
        "cost_usd": float(sum((r[2] for r in rows), Decimal(0))),
        "fee_usd": float(sum((r[5] for r in rows), Decimal(0))),
        "fee_share_of_gross_profit": float(sum((r[5] for r in rows), Decimal(0)) / gp) if gp > 0 else None,
        "cost_in_r": {"mean": statistics.fmean(cost_r), "median": statistics.median(cost_r)} if cost_r else None,
        "per_coin": _per_coin(run, rows),
        "years": score._year_table(run, curve, bcurve),
        "halt_date": halt.isoformat() if halt is not None else None,
        "after_tax_return": metrics.after_tax_return(curve[0][1], curve[-1][1], net, score.TAX_RATE),
        "skips": {k: run["skips"].get(k) for k in SKIP_KEYS},
    }


def _trade_units(rec):
    return sim._decimal(rec["shares"], "quantity")


def _per_coin(run, rows):
    """{symbol: trades, net P&L, win rate, average R} over the run's trades."""
    by = {}
    for rec, r in zip(run["trades"], rows):
        by.setdefault(rec["symbol"], []).append(r)
    return {sym: {"trades": len(rs), "net_pnl_usd": float(sum((r[0] for r in rs), Decimal(0))),
                  "win_rate": sum(1 for r in rs if r[0] > 0) / len(rs),
                  "avg_r": float(sum(x[4] for x in rs if x[4] is not None) / max(1, sum(1 for x in rs if x[4] is not None)))}
            for sym, rs in sorted(by.items())}


def score_run(run, spy_bars):
    """Score one run: the curve and SPY's on identical dates with the same starting money, the gate verdict, the figures.
    The result also holds what an attempt line takes (version, rule, window, returns, costs, gate, attempt)."""
    _check_run(run)
    curve = _curve(run)
    bcurve = score._spy_curve(spy_bars, [d for d, _ in curve], run["settings"].account_size)
    sm, bm, ver = score._read(curve, bcurve)
    out = dict(run["settings"].result_header())
    out["attempt"] = bool(out["attempt"] and run["scope"] == "all")        # a beside run is never an attempt
    out.update({"version": run["version"], "scope": run["scope"], "verdict": ver, "strategy": sm, "benchmark": bm,
                "daily_returns": score._returns(curve), "figures": _figures(run, curve, bcurve)})
    if out["attempt"]:
        c = run["costs"]
        out.update({
            "rule": run["rule"],
            "window": {"start": curve[1][0].isoformat(), "end": curve[-1][0].isoformat()},
            "returns": [[d.isoformat(), r] for (d, _), r in zip(curve[1:], score._returns(curve))],
            "costs": {"fee_taker_bps": float(c.fee_bps), "half_spread_bps": float(c.half_spread_bps),
                      "slippage_bps": float(c.slippage_bps), "multiplier": c.multiplier, "asset_class": "crypto"},
            "gate": ver})
    return out


# ---- BTC held, beside ------------------------------------------------------------------------------------------

def day_closes(source, symbol=HELD_SYMBOL):
    """{UTC date: close of that day's last bar} of the stored 5-minute store of 36.2.

    `source` is the store's folder (`data/intraday/crypto/`: the coin's `<COIN>-USD_5min.csv` with its `.meta.json`), or a
    path to one such csv, or a list of paths. Every file is read with `crypto_intake.load_5min`: the sha256 of the meta file,
    the grid, ascending times, finite positive prices and the 2024-12-02 cutoff are all checked, and any failure is a
    ScoreError. Nothing sealed is read."""
    if isinstance(source, (str, bytes)) or hasattr(source, "__fspath__"):
        source = [source]
    paths = []
    for item in source:
        paths.append(crypto_intake.path_of(symbol, item) if Path(item).is_dir() else item)
    last = {}
    for path in paths:
        try:
            rows = crypto_intake.load_5min(path)
        except crypto_intake.IntakeError as e:
            raise ScoreError(str(e)) from None
        for r in rows:
            d = r.dt.date()
            if d not in last or r.dt > last[d][0]:
                last[d] = (r.dt, r.close)
    return {d: c for d, (_, c) in last.items()}


def held_curve(closes, baseline, dates, capital):
    """Hold the coin from the baseline's last close to each SPY date's last close, no costs. A date with no bar carries the
    last close seen; one before the first bar is refused. Returns (curve, count of carried dates)."""
    known = sorted(closes)
    out, carried = [], 0
    for d in [baseline] + list(dates):
        i = bisect_left(known, d)
        if i < len(known) and known[i] == d:
            px = closes[d]
        elif i == 0:
            raise ScoreError(f"held coin: no bar on or before {d}")
        else:
            px, carried = closes[known[i - 1]], carried + 1
        out.append((d, px))
    base = out[0][1]
    return [(d, float(capital) * px / base) for d, px in out], carried


def held_line(closes, baseline, dates, capital, spy_curve, symbol=HELD_SYMBOL):
    """BTC/USD held on the same dates with the same starting money: its return, largest drop and CVaR95, and what the gate
    would say against SPY. Reported beside the versions; it never gates."""
    curve, carried = held_curve(closes, baseline, dates, capital)
    m, _, ver = score._read(curve, spy_curve)
    return {"symbol": symbol, "gates": False, "metrics": m, "verdict_vs_spy": ver,
            "total_return": None if m is None else m["total_return"],
            "max_drawdown": None if m is None else m["max_drawdown"],
            "cvar95": None if m is None else m["cvar95"], "carried_dates": carried}


# ---- the experiment -------------------------------------------------------------------------------------------

def _key(run):
    s = run["settings"]
    return run["version"], run["scope"], s.risk_pct, s.cost_multiplier


def _dsr(version, scored, n_attempts):
    """The Deflated Sharpe of `version` at 1x, 0.5%, scope all: spread of Sharpes from every version's such run."""
    mine = scored.get((version, "all", GATE_RISK, 1))
    trials = [r["daily_returns"] for (v, sc, risk, m), r in scored.items() if sc == "all" and risk == GATE_RISK and m == 1]
    if mine is None or not isinstance(n_attempts, int) or isinstance(n_attempts, bool):
        return None
    try:
        return overfit.dsr_of(mine["daily_returns"], trials, n_attempts)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def score_experiment(runs, spy_bars, n_attempts=None, attempts_path=None, held_closes=None):
    """Score every run and read the gate per version. `n_attempts` is the number of lines on the intraday attempt list
    when the result is read (all of it, I-0001's six and these six), or pass `attempts_path` and it is counted. A version
    passes if all three limbs of `engine.grid.verdict` pass at 1x and at 2x costs, at 0.5% risk, over every eligible coin, its
    Deflated Sharpe is at least 0.95 and it made trades; a figure that cannot be computed is a fail. The 4x runs, the
    BTC-and-ETH-only runs and BTC held are scored beside and never gate. None is chosen as best.
    Returns {"n_attempts", "experiment_pass", "versions": {name: {...}}, "btc_held"}."""
    runs = list(runs)
    if (n_attempts is None) == (attempts_path is None):
        raise ScoreError("give exactly one of n_attempts and attempts_path")
    if attempts_path is not None:
        n_attempts = attempts.count(attempts_path)
    first = runs[0] if runs else None
    scored = {}
    for run in runs:
        if (run["baseline"], list(run["dates"]), run["settings"].account_size) != \
                (first["baseline"], list(first["dates"]), first["settings"].account_size):
            raise ScoreError("every run must have the same baseline, SPY dates and starting money")
        k = _key(run)
        if k in scored:
            raise ScoreError(f"run {k} is given twice")
        scored[k] = score_run(run, spy_bars)
    names = []
    for run in runs:
        if run["version"] not in names:
            names.append(run["version"])
    versions = {}
    for v in names:
        legs = {m: score._gate_leg(scored.get((v, "all", GATE_RISK, m))) for m in GATE_MULTIPLIERS}
        dsr = _dsr(v, scored, n_attempts)
        base = scored.get((v, "all", GATE_RISK, 1))
        trades = base["figures"]["trades"] if base else 0
        reasons = []
        for m, leg in legs.items():
            if not leg["present"]:
                reasons.append(f"no {m}x run at 0.5%")
            elif not leg["pass"]:
                reasons.append(f"a limb failed at {m}x")
        if dsr is None:
            reasons.append("Deflated Sharpe not computable")
        elif dsr < DSR_BAR:
            reasons.append(f"Deflated Sharpe {dsr:.3f} under {DSR_BAR}")
        if trades == 0:
            reasons.append("no trades")
        mine = {f"{risk}%/{m}x": r for (vv, sc, risk, m), r in scored.items() if vv == v and sc == "all"}
        side = {f"{risk}%/{m}x": r for (vv, sc, risk, m), r in scored.items() if vv == v and sc == "btc_eth"}
        gate_names = {f"{GATE_RISK}%/{m}x" for m in GATE_MULTIPLIERS}
        versions[v] = {
            "passes": not reasons, "reasons": reasons, "deflated_sharpe": dsr, "dsr_bar": DSR_BAR,
            "n_attempts": n_attempts, "gate": {f"{m}x": legs[m] for m in legs},
            "runs": mine, "beside_gate": [k for k in mine if k not in gate_names] + [f"btc_eth/{k}" for k in side],
            "btc_eth_only": side,
        }
    held = None
    if held_closes is not None and first is not None:
        dates = [first["baseline"]] + list(first["dates"])
        spy = score._spy_curve(spy_bars, dates, first["settings"].account_size)
        held = held_line(held_closes, first["baseline"], first["dates"], first["settings"].account_size, spy)
    return {"n_attempts": n_attempts, "experiment_pass": any(x["passes"] for x in versions.values()),
            "versions": versions, "btc_held": held}


def attempt_results(result):
    """The six results that are attempts: scope all, 0.5% risk, 1x costs, in version order."""
    return [r for v in result["versions"].values() for r in v["runs"].values()
            if r["attempt"] and r["cost_multiplier"] == 1]


def report(result):
    return score.report(result)


# ---- the report (36.7, A9) ---------------------------------------------------------------------------------------

# (key in the report, words the entry's "Reported beside the gate" paragraph uses for it); a test holds both ends.
REPORT_FIGURES = (
    ("trades_by_outcome", "trades by outcome"), ("win_rate", "win rate"), ("avg_r", "average r per trade"),
    ("avg_r_interval_90", "90% bootstrap interval"), ("cost_in_r", "the cost in r"),
    ("fee_share_of_gross_profit", "fee share of gross profit"), ("per_coin", "a table per coin"),
    ("per_year", "a table by calendar year"), ("eligible_coins_a_day", "the eligible coins a day"),
    ("skips", "skip count"), ("halt_date", "the halt date"), ("btc_held", "the btc held line"),
    ("btc_eth_only", "the btc-and-eth-only run"), ("inactive_ever_eligible", "now inactive"),
    ("measured_spread", "the measured-spread line"), ("after_tax_return", "after-tax return"),
    ("survivorship", "the survivorship statement"))
COST_LEVELS = (1, 2, 4)
NOTES = (
    "The $10 minimum order notional is the build's default and is unverified: Alpaca's crypto minimum was not read from its "
    "docs (confidence 50).",
    "The 2x run doubles spread and slippage and leaves the fee alone; 4x, the BTC-and-ETH-only runs, BTC held and the "
    "measured spread are reported beside the gate and never gate.",
    "A pass is evidence for a later decision and nothing more; it starts no paper stage.",
)


def _spy_return(run):
    return run["benchmark"]["total_return"] if run.get("benchmark") else None


def _run_figures(r):
    """What the report holds for one scored run (one version at one cost level and scope)."""
    f, s = r["figures"], r["strategy"]
    return {
        "trades": f["trades"], "trades_by_outcome": f["outcomes"], "win_rate": f["win_rate"], "avg_r": f["avg_r"],
        "avg_r_interval_90": f["avg_r_interval_90"], "cost_in_r": f["cost_in_r"],
        "fee_share_of_gross_profit": f["fee_share_of_gross_profit"], "net_pnl_usd": f["net_pnl_usd"],
        "cost_usd": f["cost_usd"], "fee_usd": f["fee_usd"], "per_coin": f["per_coin"], "per_year": f["years"],
        "skips": f["skips"], "halt_date": f["halt_date"], "after_tax_return": f["after_tax_return"],
        "total_return": s["total_return"] if s else None, "spy_return": _spy_return(r),
        "max_drawdown": s["max_drawdown"] if s else None, "cvar95": s["cvar95"] if s else None,
        "gate_label": r["verdict"]["label"] if r.get("verdict") else None,
    }


def _eligible_line(counts):
    if not counts:
        return {"status": "not given", "days": 0, "median": None, "min": None, "max": None}
    v = sorted(counts.values())
    return {"status": "counted", "days": len(v), "median": statistics.median(v), "min": v[0], "max": v[-1]}


def _spread_line(measured, assumed_bps):
    """The measured-spread line: each coin's measured median half spread beside the assumed one, or the plain statement that
    none was measured. A coin with no past quotes carries no number."""
    if not measured or not measured.get("coins"):
        return {"status": "not measured", "assumed_half_spread_bps": assumed_bps, "coins": {},
                "says": "no past quotes were measured: the assumed half spread of %g bps stands, unchecked" % assumed_bps}
    coins = {}
    for sym, rec in sorted(measured["coins"].items()):
        if rec.get("status") == "measured" and rec.get("median_half_spread_bps") is not None:
            coins[sym] = {"status": "measured", "median_half_spread_bps": rec["median_half_spread_bps"],
                          "days_served": rec["days_served"], "days_sampled": rec["days_sampled"],
                          "says": "measured half spread %.2f bps against the assumed %g" % (rec["median_half_spread_bps"],
                                                                                           assumed_bps)}
        else:
            coins[sym] = {"status": rec.get("status", "no_quotes"), "median_half_spread_bps": None,
                          "days_sampled": rec.get("days_sampled"),
                          "says": "no past quotes served: no number" + (f" ({rec['error_type']})" if rec.get("error_type") else "")}
    return {"status": measured.get("status", "measured"), "assumed_half_spread_bps": assumed_bps, "coins": coins,
            "sample_days_asked": measured.get("sample_days_asked"), "says": "a first look; it never gates (ADR-0044)"}


def build_report(result, *, eligible_counts, inactive_ever_eligible, measured_spread, assumed_half_spread_bps):
    """The report of the experiment: every figure the entry lists beside the gate, per version, plus the survivorship statement.

    `result` is `score_experiment`'s. `eligible_counts` is {ISO date: eligible coins that day} (crypto_floors.eligible_counts).
    `inactive_ever_eligible` is {"symbols": [...], "count": n} (crypto_floors.inactive_ever_eligible). `measured_spread` is
    `crypto_intake.measure_spread`'s answer, or None when no quote sample was taken. Pure; returns plain JSON-able data."""
    gate_key = lambda m: f"{GATE_RISK}%/{m}x"             # noqa: E731
    versions = {}
    for name, v in result["versions"].items():
        at = {f"{m}x": _run_figures(v["runs"][gate_key(m)]) for m in COST_LEVELS if gate_key(m) in v["runs"]}
        side = {k.split("/", 1)[1]: _run_figures(r) for k, r in sorted(v["btc_eth_only"].items())}
        versions[name] = {"passes": v["passes"], "reasons": v["reasons"], "deflated_sharpe": v["deflated_sharpe"],
                          "gate": {k: {"present": g["present"], "pass": g["pass"], "limbs": g["limbs"]}
                                   for k, g in v["gate"].items()},
                          "at_cost": at, "btc_eth_only": side}
    held = result.get("btc_held")
    inactive = inactive_ever_eligible or {"symbols": [], "count": None}
    return score.report({
        "experiment": RUN, "n_attempts": result["n_attempts"], "experiment_pass": result["experiment_pass"],
        "reading": "evidence for a later decision, nothing more; a fail closes the question",
        "survivorship": crypto_universe.BIAS_STATEMENT,
        "versions": versions,
        "btc_held": held if held is not None else {"status": "not computed", "gates": False},
        "eligible_coins_a_day": _eligible_line(eligible_counts),
        "inactive_ever_eligible": {"count": inactive.get("count"), "symbols": list(inactive.get("symbols", []))},
        "measured_spread": _spread_line(measured_spread, assumed_half_spread_bps),
        "notes": list(NOTES)})


def _pct(x):
    return "n/a" if x is None else f"{x * 100:+.2f}%"


def _num(x, fmt="{:.2f}"):
    return "n/a" if x is None else fmt.format(x)


def report_lines(rep):
    """The report as plain text lines (what the run prints). Every figure of `build_report` that fits a line is here."""
    out = [f"{rep['experiment']}: attempts counted {rep['n_attempts']}; experiment {'passes' if rep['experiment_pass'] else 'fails'}",
           rep["survivorship"]]
    e = rep["eligible_coins_a_day"]
    out.append(f"eligible coins a day: median {e['median']}, range {e['min']} to {e['max']} over {e['days']} days; "
               f"ever eligible and now inactive: {rep['inactive_ever_eligible']['count']}")
    h = rep["btc_held"]
    out.append("BTC held: " + (f"return {_pct(h['total_return'])}, largest drop {_num(h['max_drawdown'], '{:.3f}')}, "
                               f"CVaR95 {_num(h['cvar95'], '{:.4f}')}" if h.get("metrics") else "not computed"))
    for name, v in rep["versions"].items():
        out.append(f"{name}: {'PASSES' if v['passes'] else 'fails'} ({'; '.join(v['reasons']) or 'all limbs, both costs, bar met'}); "
                   f"Deflated Sharpe {_num(v['deflated_sharpe'], '{:.3f}')}")
        for k, f in v["at_cost"].items():
            out.append(f"  {k}: trades {f['trades']}, outcomes {f['trades_by_outcome']}, win rate {_num(f['win_rate'], '{:.3f}')}, "
                       f"avg R {_num(f['avg_r'], '{:+.3f}')} (90% {f['avg_r_interval_90'] and [round(x, 3) for x in f['avg_r_interval_90']]}), "
                       f"cost in R {f['cost_in_r'] and round(f['cost_in_r']['mean'], 3)}, fee share of gross profit "
                       f"{_num(f['fee_share_of_gross_profit'], '{:.3f}')}, return {_pct(f['total_return'])} vs SPY {_pct(f['spy_return'])}, "
                       f"after tax {_pct(f['after_tax_return'])}, halt {f['halt_date'] or 'none'}")
        for k, f in v["btc_eth_only"].items():
            out.append(f"  BTC and ETH only {k}: trades {f['trades']}, return {_pct(f['total_return'])}")
    m = rep["measured_spread"]
    out.append(f"measured spread ({m['status']}): {m['says']}")
    for sym, c in m["coins"].items():
        out.append(f"  {sym}: {c['says']}")
    out += [f"note: {n}" for n in rep["notes"]]
    return out
