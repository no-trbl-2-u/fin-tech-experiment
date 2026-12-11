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

BTC/USD held on the same dates is the second line, `held_line`: reported with its return, largest drop and CVaR95, never part
of the pass mark.
"""
import csv
import math
from bisect import bisect_left
from datetime import datetime
from decimal import Decimal

from engine import holdout, overfit
from engine.intraday import attempts, crypto_sim, score, sim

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


def _figures(run):
    rows = [_trade_pnl(r, run["costs"]) for r in run["trades"]]
    n = len(rows)
    outcomes = {o: sum(1 for r in run["trades"] if r["trade"].outcome == o) for o in sim.OUTCOMES}
    rs = [r[4] for r in rows if r[4] is not None]
    gp = sum((r[1] for r in rows if r[1] > 0), Decimal(0))
    return {
        "trades": n, "outcomes": outcomes,
        "win_rate": (sum(1 for r in rows if r[0] > 0) / n) if n else None,
        "avg_r": float(sum(rs) / len(rs)) if rs else None,
        "avg_r_interval_90": score._bootstrap([float(x) for x in rs]),
        "net_pnl_usd": float(sum((r[0] for r in rows), Decimal(0))),
        "cost_usd": float(sum((r[2] for r in rows), Decimal(0))),
        "fee_usd": float(sum((r[5] for r in rows), Decimal(0))),
        "fee_share_of_gross_profit": float(sum((r[5] for r in rows), Decimal(0)) / gp) if gp > 0 else None,
        "skips": {k: run["skips"].get(k) for k in SKIP_KEYS},
    }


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
                "daily_returns": score._returns(curve), "figures": _figures(run)})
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

def day_closes(paths):
    """{UTC date: close of that day's last bar} from stored 5-minute files (`datetime,open,high,low,close,volume`,
    `datetime` a UTC 'YYYY-MM-DD HH:MM'). `paths` is one path or several (a file per coin or per day). A date after
    2024-12-02 is refused: nothing sealed is read."""
    if isinstance(paths, (str, bytes)) or hasattr(paths, "__fspath__"):
        paths = [paths]
    last = {}
    for path in paths:
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                try:
                    when = datetime.strptime(row["datetime"], "%Y-%m-%d %H:%M")
                    close = float(row["close"])
                except (KeyError, ValueError, TypeError):
                    raise ScoreError(f"{path}: a bar row is not datetime and close") from None
                if when.date() > holdout.TUNING_END:
                    raise ScoreError(f"{path}: a bar dated {when.date()} is after {holdout.TUNING_END}")
                if not math.isfinite(close) or close <= 0:
                    raise ScoreError(f"{path}: close must be a positive number")
                if when.date() not in last or when > last[when.date()][0]:
                    last[when.date()] = (when, close)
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
