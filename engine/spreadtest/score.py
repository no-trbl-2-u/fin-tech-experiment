"""The scorer of the options spread past-data test (plan 44, chunk 44.10, A10; Design items 10 and 11).

Pure code: the replay's runs in, a verdict and a table out. It reads no file but the attempt list when asked to count it,
and writes nothing. It calls `engine.grid.verdict`, `engine.metrics` and `engine.overfit.dsr_of` unchanged.

A run is a dict (`engine.spreadtest.runner.replay` builds it):
  version, rule     the version's name ("C", "D") and its dials
  multiplier        the cost multiplier (1 or 2)
  curve             [(date, equity)], the baseline first; both curves start with the pot on it
  trades            one dict per spread opened: underlying, kind, open_date, close_date, reason, contracts, pnl_usd
  skips             counts of what the run did not do, by reason
  halt_date         the first date the 22% halt was latched, or None

The gate (Design item 10): a version passes if all three limbs of `engine.grid.verdict` pass against SPY at 1x and at 2x
costs, its Deflated Sharpe (1x, N the lines on the attempt list, the spread of Sharpes from the versions' 1x runs) is at
least 0.95, it opened at least one spread, and the run is not labelled "model-priced, not evidence" (Design item 4: such a
run cannot pass). A figure that cannot be computed is a fail. Neither version is "best".

The limits table (Design item 11, ADR-0069 item 12) is what the same rule would have done at other limit numbers. Its rows
say `hypothetical` and carry no verdict: it gates nothing.
"""
from engine import grid, metrics, overfit

DSR_BAR = 0.95                    # the owner's bar, as ADR-0047 term 11 and ADR-0036
GATE_MULTIPLIERS = (1, 2)
TABLE_LABEL = "what could have been: hypothetical, at other limit numbers than the pot's; it gates nothing"


class ScoreError(ValueError):
    """A run or input the scorer refuses. Nothing is scored."""


def _returns(curve):
    v = [e for _, e in curve]
    return [(v[i + 1] / v[i] - 1) if v[i] > 0 else 0.0 for i in range(len(v) - 1)]    # past a wipe-out: 0


def _check_run(run):
    for k in ("version", "multiplier", "curve", "trades", "skips"):
        if k not in run:
            raise ScoreError(f"run: {k} is missing")
    curve = run["curve"]
    if len(curve) < 3:
        raise ScoreError("run: the curve needs a baseline and at least two dates")
    if any(b[0] <= a[0] for a, b in zip(curve, curve[1:])):
        raise ScoreError("run: curve dates must be ascending")


def _spy_curve(spy_bars, dates, capital):
    try:
        return metrics.benchmark_curve(spy_bars, dates, float(capital))
    except metrics.MetricsError as e:
        raise ScoreError(f"SPY: {e}") from None


def _read(curve, bcurve):
    """(strategy metrics, benchmark metrics, verdict) with the third limb's CVaR95 added; None for a figure that cannot be
    computed (a curve that is not positive)."""
    try:
        sm, bm = metrics.compute(curve), metrics.compute(bcurve)
        sm["cvar95"], bm["cvar95"] = metrics.cvar(_returns(curve)), metrics.cvar(_returns(bcurve))
    except metrics.MetricsError:
        return None, None, None
    return sm, bm, grid.verdict(sm, bm)


def _figures(run):
    done = list(run["trades"])
    n = len(done)
    pnl = [t["pnl_usd"] for t in done if t.get("pnl_usd") is not None]
    by = {}
    for t in done:
        by[t["reason"]] = by.get(t["reason"], 0) + 1
    per = {}
    for t in done:
        per.setdefault(t["underlying"], []).append(t.get("pnl_usd"))
    return {"trades": n, "by_exit_reason": by,
            "win_rate": (sum(1 for x in pnl if x > 0) / len(pnl)) if pnl else None,
            "net_pnl_usd": sum(pnl) if pnl else 0.0,
            "per_underlying": {u: {"trades": len(v), "net_pnl_usd": sum(x for x in v if x is not None)}
                               for u, v in sorted(per.items())},
            "skips": dict(sorted(run["skips"].items())), "halt_date": run.get("halt_date")}


def score_run(run, spy_bars):
    """One run: its curve and SPY's on identical dates with the same starting money, the gate verdict, the figures."""
    _check_run(run)
    curve = list(run["curve"])
    bcurve = _spy_curve(spy_bars, [d for d, _ in curve], curve[0][1])
    sm, bm, ver = _read(curve, bcurve)
    return {"version": run["version"], "multiplier": run["multiplier"], "rule": run.get("rule"),
            "window": {"start": curve[0][0].isoformat(), "end": curve[-1][0].isoformat()},
            "verdict": ver, "strategy": sm, "benchmark": bm, "daily_returns": _returns(curve),
            "figures": _figures(run)}


def _gate_leg(r):
    v = None if r is None else r["verdict"]
    return {"present": r is not None, "limbs": v, "pass": bool(v and v["gate_pass"])}


def _dsr(version, scored, n_attempts):
    """The Deflated Sharpe of `version` at 1x: the spread of Sharpes from every version's 1x run."""
    mine = scored.get((version, 1))
    trials = [r["daily_returns"] for (v, m), r in scored.items() if m == 1]
    if mine is None or not isinstance(n_attempts, int) or isinstance(n_attempts, bool):
        return None
    try:
        return overfit.dsr_of(mine["daily_returns"], trials, n_attempts)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def score_experiment(runs, spy_bars, n_attempts, label=None):
    """Score every run and read the gate per version. `n_attempts` is the number of lines on the attempt list when the
    result is read (the runner counts it). `label`, when it is "model-priced, not evidence", makes every version fail
    (Design item 4); any other text is kept as a note. Returns {"n_attempts", "label", "experiment_pass", "versions"}."""
    runs = list(runs)
    scored = {}
    for run in runs:
        k = (run["version"], run["multiplier"])
        if k in scored:
            raise ScoreError(f"run {k} is given twice")
        scored[k] = score_run(run, spy_bars)
    names = []
    for run in runs:
        if run["version"] not in names:
            names.append(run["version"])
    cannot_pass = label is not None and label.strip().lower().startswith("model-priced")
    versions = {}
    for v in names:
        legs = {m: _gate_leg(scored.get((v, m))) for m in GATE_MULTIPLIERS}
        dsr = _dsr(v, scored, n_attempts)
        base = scored.get((v, 1))
        trades = base["figures"]["trades"] if base else 0
        reasons = []
        for m, leg in legs.items():
            if not leg["present"]:
                reasons.append(f"no {m}x run")
            elif not leg["pass"]:
                reasons.append(f"a limb failed at {m}x")
        if dsr is None:
            reasons.append("Deflated Sharpe not computable")
        elif dsr < DSR_BAR:
            reasons.append(f"Deflated Sharpe {dsr:.3f} under {DSR_BAR}")
        if trades == 0:
            reasons.append("no trades")
        if cannot_pass:
            reasons.append(f"labelled {label!r}: cannot pass")
        versions[v] = {"passes": not reasons, "reasons": reasons, "deflated_sharpe": dsr, "dsr_bar": DSR_BAR,
                       "n_attempts": n_attempts, "gate": {f"{m}x": legs[m] for m in legs},
                       "runs": {f"{m}x": r for (vv, m), r in scored.items() if vv == v}}
    return {"n_attempts": n_attempts, "label": label,
            "experiment_pass": any(x["passes"] for x in versions.values()), "versions": versions}


def limits_row(run, spy_bars, limits):
    """One row of the limits table: the limit numbers, the return, largest drop, CVaR95 and trades the same rule would have
    had at them, and SPY's return. Marked hypothetical; no verdict."""
    s = score_run(run, spy_bars)
    sm, bm = s["strategy"], s["benchmark"]
    return {"version": run["version"], "limits": dict(limits), "hypothetical": True,
            "total_return": None if sm is None else sm["total_return"],
            "max_drawdown": None if sm is None else sm["max_drawdown"],
            "cvar95": None if sm is None else sm["cvar95"],
            "spy_return": None if bm is None else bm["total_return"],
            "trades": s["figures"]["trades"], "halt_date": run.get("halt_date")}


def limits_table(rows):
    """The table as plain data: its label and the rows (a row for each version and each set of limit numbers)."""
    return {"label": TABLE_LABEL, "gates": False, "rows": list(rows)}
