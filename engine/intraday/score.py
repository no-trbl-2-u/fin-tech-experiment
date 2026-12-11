"""The scorer of the opening-range test (spec 29, chunk 29.8, A13, A14, D122, ADR-0047 terms 8 and 11).

Pure code: the replay's runs in, a verdict and a report out. It reads no file but the attempt list when asked
to count it, and writes only under `results/intraday/`. It calls `engine.grid.verdict`, `engine.metrics` and
`engine.overfit.dsr_of` unchanged.

A run is a dict (one version at one cost multiplier and one risk setting):
  version, rule      the version's name and its dials (range minutes, target R)
  settings           `sim.RunSettings` (account size, risk, cost multiplier)
  costs              `sim.CostSet` the fills paid
  baseline           the session date the account starts on (SPY's base close is that date's)
  session_closes     {session date: 16:00 or 13:00 `time`} for every session after the baseline
  trades             one dict per executed trade: date, symbol, shares, trade (`sim.Trade`), equity (the
                     account equity when it was sized)
  skips              counts: `sim.tally`, `sim.tally_orders` and the run's own `daily_stop` and `halt`
  max_position_pct   the limit the sizing was cut to (to tell a size set by the cap)
  marks              optional [(date, equity)] 5-minute marks of the account, for the intraday drawdown

The gate (entry "Pass/fail numbers"): a version passes if all three limbs of `engine.grid.verdict` pass at 1x
and at 2x costs, at 0.5% risk, and its Deflated Sharpe (1x, 0.5%, N lines on the intraday attempt list, the
spread of Sharpes from the versions' 1x 0.5% runs) is at least 0.95, and it made trades. A figure that cannot
be computed is a fail. The 0.25% runs are scored and shown beside; they never gate. No version is "best".
Cash earns nothing in the gated run (D122); the T-bill variant is beside.

Defaults taken where the entry is silent: day one of the curve is the baseline (no trade may fall on it); R per
trade is the net P&L per share over (entry - stop); the interval is a 5-95 percentile bootstrap of the mean
(2,000 draws, seed 0); cost share is costs over (gross profit + gross loss, both positive); exposure is the
union of the minutes any position was open over the session minutes; the year table anchors a year on the last
point of the year before; the T-bill rate of a session is the latest one on or before it, credited on the
previous equity.
"""
import json
import os
import random
from decimal import Decimal

from engine import grid, metrics, overfit
from engine.intraday import attempts, clock, sim

GATE_RISK = Decimal("0.5")
DSR_BAR = 0.95                     # ADR-0047 term 11: the owner's bar, the value ADR-0036 uses
TAX_RATE = 0.24                    # CHARTER.md s3, ADR-0025
BOOT_DRAWS, BOOT_SEED, BOOT_LEVEL = 2000, 0, 0.90
REPORT_PARTS = ("results", "intraday")
RUN_SKIPS = ("daily_stop", "halt")
SKIP_KEYS = sim.SKIPS + sim.ORDER_SKIPS + RUN_SKIPS


class ScoreError(ValueError):
    """A run or input the scorer refuses. Nothing is scored."""


# ---- curves ---------------------------------------------------------------------------------------------------

def _trade_pnl(rec, costs):
    """(net P&L, gross P&L, cost, traded dollars, R) of one trade record; fills pay the run's costs."""
    t, n = rec["trade"], rec["shares"]
    ef, xf = sim.fill_price("buy", t.entry, costs), sim.fill_price("sell", t.exit, costs)
    gross = n * (sim._dec(t.exit) - sim._dec(t.entry))
    net = n * (xf - ef) - 2 * costs.commission_usd
    risk = sim._dec(t.entry) - sim._dec(t.stop)
    return net, gross, gross - net, n * (ef + xf), (net / n / risk if n and risk > 0 else None)


def _dates(run):
    base, closes = run["baseline"], run["session_closes"]
    days = sorted(closes)
    if not days or days[0] <= base:
        raise ScoreError("session_closes must hold at least one session, all after the baseline")
    return [base] + days


def _check_run(run):
    for k in ("version", "rule", "settings", "costs", "baseline", "session_closes", "trades", "skips"):
        if k not in run:
            raise ScoreError(f"run: {k} is missing")
    days = set(run["session_closes"])
    for rec in run["trades"]:
        if rec["date"] not in days:
            raise ScoreError(f"trade on {rec['date']} is not on a session after the baseline")
        if not isinstance(rec["shares"], int) or rec["shares"] <= 0:
            raise ScoreError("trade: shares must be a positive whole number")


def _curve(run, rf=None):
    """The account's end-of-day equity by date, baseline first. With `rf` cash earns the T-bill rate."""
    dates = _dates(run)
    pnl = {d: Decimal(0) for d in dates}
    for rec in run["trades"]:
        pnl[rec["date"]] += _trade_pnl(rec, run["costs"])[0]
    eq, out, rate = run["settings"].account_size, [], 0.0
    known = sorted(rf) if rf else []
    for i, d in enumerate(dates):
        if i:
            if rf:
                prior = [k for k in known if k <= d]
                rate = rf[prior[-1]] if prior else 0.0
                eq = eq + eq * Decimal(repr(rate))
            eq = eq + pnl[d]
        out.append((d, float(eq)))
    return out


def _spy_curve(spy_bars, dates, capital):
    try:
        return metrics.benchmark_curve(spy_bars, dates, float(capital))
    except metrics.MetricsError as e:
        raise ScoreError(f"SPY: {e}") from None


def _returns(curve):
    v = [e for _, e in curve]
    return [(v[i + 1] / v[i] - 1) if v[i] > 0 else 0.0 for i in range(len(v) - 1)]   # past a wipe-out: 0


def _read(curve, bcurve):
    """(strategy metrics, benchmark metrics, verdict) with the third limb's CVaR95 added; None when a figure
    cannot be computed (a curve that is not positive)."""
    try:
        sm, bm = metrics.compute(curve), metrics.compute(bcurve)
        sm["cvar95"], bm["cvar95"] = metrics.cvar(_returns(curve)), metrics.cvar(_returns(bcurve))
    except metrics.MetricsError:
        return None, None, None
    return sm, bm, grid.verdict(sm, bm)


# ---- the figures beside the gate (A14) ------------------------------------------------------------------------

def _bootstrap(rs):
    if not rs:
        return None
    rng, n = random.Random(BOOT_SEED), len(rs)
    bits, k = rng.getrandbits, n.bit_length()

    def resample_mean():
        # rng.choice(rs) is rs[rng._randbelow(n)]: k bits at a time, drawn again while the number is n or more.
        # The same draws in the same order, without the call layers; the list is summed as before.
        out = []
        for _ in range(n):
            r = bits(k)
            while r >= n:
                r = bits(k)
            out.append(rs[r])
        return sum(out) / n
    means = sorted(resample_mean() for _ in range(BOOT_DRAWS))
    lo = means[int((1 - BOOT_LEVEL) / 2 * BOOT_DRAWS)]
    hi = means[int((1 + BOOT_LEVEL) / 2 * BOOT_DRAWS) - 1]
    return [lo, hi]


def _exposure(run):
    minutes, total = {}, 0
    for d, close in run["session_closes"].items():
        total += len(clock.slots(close)) * clock.SLOT_MINUTES
        minutes[d] = set()
    for rec in run["trades"]:
        t = rec["trade"]
        a = clock.slot_index(t.entry_time, run["session_closes"][rec["date"]])
        b = clock.slot_index(t.exit_time, run["session_closes"][rec["date"]])
        minutes[rec["date"]].update(range(a * 5, b * 5))
    return sum(len(s) for s in minutes.values()) / total if total else None


def _year_table(run, curve, bcurve):
    rows, years = [], sorted({d.year for d, _ in curve})
    for y in years:
        idx = [i for i, (d, _) in enumerate(curve) if d.year == y]
        lo = max(idx[0] - 1, 0)
        seg, bseg = [e for _, e in curve[lo:idx[-1] + 1]], [e for _, e in bcurve[lo:idx[-1] + 1]]
        rows.append({"year": y, "return": seg[-1] / seg[0] - 1 if seg[0] > 0 else None,
                     "spy_return": bseg[-1] / bseg[0] - 1,
                     "max_drawdown": metrics.max_drawdown(seg),
                     "trades": sum(1 for r in run["trades"] if r["date"].year == y)})
    return rows


def _cap_share(run):
    cap = Decimal(str(run["max_position_pct"])) if run.get("max_position_pct") is not None else None
    if cap is None or not run["trades"]:
        return None
    risk, hits = run["settings"].risk_pct, 0
    for rec in run["trades"]:
        e, s, eq = sim._dec(rec["trade"].entry), sim._dec(rec["trade"].stop), sim._decimal(rec["equity"], "equity")
        if int(eq * cap / 100 / e) <= int(eq * risk / 100 / (e - s)):
            hits += 1
    return hits / len(run["trades"])


def _figures(run, curve, bcurve):
    n = len(run["trades"])
    rows = [_trade_pnl(r, run["costs"]) for r in run["trades"]]
    outcomes = {o: sum(1 for r in run["trades"] if r["trade"].outcome == o) for o in sim.OUTCOMES}
    rs = [r[4] for r in rows if r[4] is not None]
    gp = sum(r[1] for r in rows if r[1] > 0)
    gl = -sum(r[1] for r in rows if r[1] < 0)
    cost, years = sum(r[2] for r in rows), (curve[-1][0] - curve[0][0]).days / 365.25
    avg_eq = sum(e for _, e in curve[1:]) / len(curve[1:])
    avg_eq = avg_eq if avg_eq > 0 else None
    net = float(sum(r[0] for r in rows))
    marks = run.get("marks")
    return {
        "trades": n, "outcomes": outcomes,
        "win_rate": (sum(1 for r in rows if r[0] > 0) / n) if n else None,
        "avg_r": float(sum(rs) / len(rs)) if rs else None,
        "avg_r_interval_90": _bootstrap([float(x) for x in rs]),
        "exposure": _exposure(run),
        "turnover_per_year": float(sum(r[3] for r in rows)) / avg_eq / years if n and years > 0 and avg_eq else None,
        "cost_share": float(cost / (gp + gl)) if (gp + gl) > 0 else None,
        "cost_usd": float(cost),
        "years": _year_table(run, curve, bcurve),
        "intraday_max_drawdown": metrics.max_drawdown([float(e) for _, e in marks]) if marks else None,
        "after_tax_return": metrics.after_tax_return(curve[0][1], curve[-1][1], net, TAX_RATE),
        "skips": {k: run["skips"].get(k) for k in SKIP_KEYS},
        "cap_sized_share": _cap_share(run),
    }


# ---- one run, then the experiment -----------------------------------------------------------------------------

def score_run(run, spy_bars, rf=None):
    """Score one run: curves on identical dates, the gate verdict, the figures beside it, the T-bill variant.
    The result also holds what an attempt line takes (version, rule, window, returns, costs, gate, attempt)."""
    _check_run(run)
    curve = _curve(run)
    bcurve = _spy_curve(spy_bars, [d for d, _ in curve], run["settings"].account_size)
    sm, bm, ver = _read(curve, bcurve)
    s = run["settings"]
    out = dict(s.result_header())
    out.update({"version": run["version"], "verdict": ver, "strategy": sm, "benchmark": bm,
                "daily_returns": _returns(curve), "figures": _figures(run, curve, bcurve)})
    if out["attempt"]:                      # a 0.25% run carries no attempt-line field (D?risk-dial-attempt)
        out.update({
            "rule": run["rule"],
            "window": {"start": curve[1][0].isoformat(), "end": curve[-1][0].isoformat()},
            "returns": [[d.isoformat(), r] for (d, _), r in zip(curve[1:], _returns(curve))],
            "costs": {"half_spread_bps": float(run["costs"].half_spread_bps),
                      "slippage_bps": float(run["costs"].slippage_bps),
                      "commission_usd": float(run["costs"].commission_usd),
                      "multiplier": run["costs"].multiplier},
            "gate": ver})
    if rf is not None:
        tc = _curve(run, rf)
        tm, _, tv = _read(tc, bcurve)
        out["tbill"] = {"metrics": tm, "verdict": tv}
    else:
        out["tbill"] = None
    return out


def _key(run):
    s = run["settings"]
    return run["version"], s.risk_pct, s.cost_multiplier


def _dsr(version, scored, n_attempts):
    """The Deflated Sharpe of `version` at 1x, 0.5%: spread of Sharpes from every version's 1x 0.5% run."""
    mine = scored.get((version, GATE_RISK, 1))
    trials = [r["daily_returns"] for (v, risk, m), r in scored.items() if risk == GATE_RISK and m == 1]
    if mine is None or not isinstance(n_attempts, int) or isinstance(n_attempts, bool):
        return None
    try:
        return overfit.dsr_of(mine["daily_returns"], trials, n_attempts)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def _gate_leg(r):
    v = None if r is None else r["verdict"]
    return {"present": r is not None, "limbs": v, "pass": bool(v and v["gate_pass"])}


def score_experiment(runs, spy_bars, n_attempts=None, attempts_path=None, rf=None):
    """Score every run and read the gate per version. `n_attempts` is the number of lines on the intraday
    attempt list when the result is read (or pass `attempts_path` and it is counted). Returns
    {"n_attempts", "experiment_pass", "versions": {name: {...}}}: the experiment passes if at least one
    version passes; none is chosen as best."""
    runs = list(runs)
    if (n_attempts is None) == (attempts_path is None):
        raise ScoreError("give exactly one of n_attempts and attempts_path")
    if attempts_path is not None:
        n_attempts = attempts.count(attempts_path)
    scored = {}
    for run in runs:
        k = _key(run)
        if k in scored:
            raise ScoreError(f"run {k} is given twice")
        scored[k] = score_run(run, spy_bars, rf)
    names = []
    for run in runs:
        if run["version"] not in names:
            names.append(run["version"])
    versions = {}
    for v in names:
        legs = {m: _gate_leg(scored.get((v, GATE_RISK, m))) for m in sim.COST_MULTIPLIERS}
        dsr = _dsr(v, scored, n_attempts)
        base = scored.get((v, GATE_RISK, 1))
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
        versions[v] = {
            "passes": not reasons, "reasons": reasons, "deflated_sharpe": dsr, "dsr_bar": DSR_BAR,
            "n_attempts": n_attempts, "gate": {f"{m}x": legs[m] for m in legs},
            "runs": {f"{risk}%/{m}x": r for (vv, risk, m), r in scored.items() if vv == v},
            "beside_gate": [f"{risk}%/{m}x" for (vv, risk, m) in scored if vv == v and risk != GATE_RISK],
        }
    return {"n_attempts": n_attempts, "experiment_pass": any(x["passes"] for x in versions.values()),
            "versions": versions}


# ---- the report -------------------------------------------------------------------------------------------------

def _guard(path):
    parts = os.path.normpath(os.fspath(path)).split(os.sep)
    if tuple(parts[-3:-1]) != REPORT_PARTS:
        raise ScoreError(f"path: the report goes under {'/'.join(REPORT_PARTS)}/, not {os.fspath(path)}")


def _plain(x):
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    if isinstance(x, Decimal):
        return float(x)
    if hasattr(x, "isoformat"):
        return x.isoformat()
    return x


def report(result):
    """The report: the scored experiment as plain JSON-able data (dates as text, no objects)."""
    return _plain(result)


def write_report(path, result):
    """Write the report as JSON to `results/intraday/<name>.json`; refuses any other folder."""
    _guard(path)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report(result), f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
