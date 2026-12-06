"""Check-in 2 analysis: why did QQQ weekly 26 pass, and how much of the clean results is luck?

Re-runs ALREADY REGISTERED combinations only (cost multiplier 1, tuning window, holdout never
loaded), so it adds no attempts. Each re-run is checked against results/grid-NNNN.json.
  python3 scripts/analyze_checkin.py [--out results/analysis-checkin2.json]
Refs: Bailey & Lopez de Prado (2014) Deflated Sharpe Ratio; Bailey, Borwein, Lopez de Prado,
Zhu (2015) Probability of Backtest Overfitting (CSCV). Standard library only.
"""
import argparse
import itertools
import json
import math
import sys
from datetime import date
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ND = NormalDist()
EULER = 0.5772156649015329
RUNS = [("0006", "docs/checkins/2026-12-04d-grid.yaml"), ("0008", "docs/checkins/2026-12-04e-grid.yaml"),
        ("0010", "docs/checkins/2026-12-04g-grid.yaml"), ("0013", "docs/checkins/2026-12-04j-grid.yaml")]
CRISES = [("2018-09-21", "2019-04-30"), ("2020-02-14", "2020-08-31"), ("2022-01-01", "2023-01-31")]
TARGET = ("0010", {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26, "cost_multiplier": 1})


# ---------- pure maths ----------
def rets(values):
    return [values[i + 1] / values[i] - 1 for i in range(len(values) - 1)]


def mean(x):
    return sum(x) / len(x)


def sd(x):
    m = mean(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))


def sharpe(r, ann=1.0):
    """Mean/sd of returns (zero risk-free), times sqrt(ann)."""
    s = sd(r)
    return mean(r) / s * math.sqrt(ann) if s > 0 else 0.0


def skew_kurt(r):
    """Population skewness and (non-excess) kurtosis."""
    m, n = mean(r), len(r)
    m2 = sum((v - m) ** 2 for v in r) / n
    m3 = sum((v - m) ** 3 for v in r) / n
    m4 = sum((v - m) ** 4 for v in r) / n
    return m3 / m2 ** 1.5, m4 / m2 ** 2


def psr(sr, sr_star, T, skew, kurt):
    """Probabilistic Sharpe Ratio (per-period Sharpes). P(true SR > sr_star)."""
    den = 1 - skew * sr + (kurt - 1) / 4 * sr * sr
    return ND.cdf((sr - sr_star) * math.sqrt(T - 1) / math.sqrt(den))


def expected_max_sharpe(var, n):
    """E[max SR] over n independent trials with Sharpe variance var (Bailey & LdP 2014)."""
    return math.sqrt(var) * ((1 - EULER) * ND.inv_cdf(1 - 1 / n) + EULER * ND.inv_cdf(1 - 1 / (n * math.e)))


def dsr(sr, var, n, T, skew, kurt):
    return psr(sr, expected_max_sharpe(var, n), T, skew, kurt)


def ols(y, x):
    """y = a + b x. Returns (beta, alpha, correlation)."""
    mx, my = mean(x), mean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    syy = sum((b - my) ** 2 for b in y)
    return sxy / sxx, my - sxy / sxx * mx, sxy / math.sqrt(sxx * syy)


def max_dd(values):
    peak, worst = values[0], 0.0
    for v in values:
        peak = max(peak, v)
        worst = max(worst, (peak - v) / peak)
    return worst


def capture(strat, bench):
    """Up/down capture: mean strategy return / mean benchmark return in up (down) benchmark periods."""
    up = [(s, b) for s, b in zip(strat, bench) if b > 0]
    dn = [(s, b) for s, b in zip(strat, bench) if b < 0]
    return (mean([s for s, _ in up]) / mean([b for _, b in up]),
            mean([s for s, _ in dn]) / mean([b for _, b in dn]))


def period_returns(dates, values, key):
    """Compounded return per period; key(date) names the period. First period starts at values[0]."""
    out, last_key, base, prev = {}, None, values[0], values[0]
    for d, v in zip(dates, values):
        k = key(d)
        if last_key is not None and k != last_key:
            out[last_key] = prev / base - 1
            base = prev
        last_key, prev = k, v
    out[last_key] = prev / base - 1
    return out


def window_return(dates, values, start, end):
    """Return from the last close before `start` (or first point) to the last close on/before `end`."""
    pre = [v for d, v in zip(dates, values) if d < start]
    base = pre[-1] if pre else values[0]
    inside = [v for d, v in zip(dates, values) if d <= end]
    return inside[-1] / base - 1


def splice_year(dates, strat_r, spy_r, year):
    """Daily returns of the strategy, with every day in `year` replaced by SPY's. Returns a value path from 1."""
    path, v = [1.0], 1.0
    for d, s, b in zip(dates[1:], strat_r, spy_r):
        v *= 1 + (b if d.year == year else s)
        path.append(v)
    return path


def cscv(matrix, S=16):
    """matrix: trials x days (returns). Returns dict with pbo, logits, n_combos.
    Leading remainder days are dropped so blocks are equal. Best-by-Sharpe in sample; OOS rank by
    Sharpe (ties share the average rank); omega = rank/(N+1); logit = ln(omega/(1-omega))."""
    n, T = len(matrix), len(matrix[0])
    L = T // S
    off = T - L * S
    stats = []                       # stats[trial][block] = (sum, sumsq)
    for row in matrix:
        r = row[off:]
        stats.append([(sum(r[b * L:(b + 1) * L]), sum(v * v for v in r[b * L:(b + 1) * L])) for b in range(S)])

    def sr(i, blocks):
        m = len(blocks) * L
        s1 = sum(stats[i][b][0] for b in blocks)
        s2 = sum(stats[i][b][1] for b in blocks)
        var = (s2 - s1 * s1 / m) / (m - 1)
        return (s1 / m) / math.sqrt(var) if var > 0 else 0.0

    logits = []
    for ins in itertools.combinations(range(S), S // 2):
        oos = [b for b in range(S) if b not in ins]
        sin = [sr(i, ins) for i in range(n)]
        best = max(range(n), key=lambda i: sin[i])
        sout = [sr(i, oos) for i in range(n)]
        lower = sum(1 for v in sout if v < sout[best])
        ties = sum(1 for v in sout if v == sout[best])
        rank = lower + (ties + 1) / 2
        w = rank / (n + 1)
        logits.append(math.log(w / (1 - w)))
    ls = sorted(logits)
    med = (ls[len(ls) // 2 - 1] + ls[len(ls) // 2]) / 2 if len(ls) % 2 == 0 else ls[len(ls) // 2]
    return {"pbo": sum(1 for v in logits if v < 0) / len(logits),
            "pbo_le_median": sum(1 for v in logits if v <= 0) / len(logits),
            "median_logit": med, "n_combos": len(logits), "block_days": L, "days_used": L * S, "days_dropped": off}


# ---------- engine re-runs ----------
def rerun(exp, spec_path):
    """Re-run one registered grid at cost 1. Returns [(combo, dates, equity, holds)] after checking
    total return and max drawdown against the stored result."""
    from engine import grid
    spec = grid.load_spec(ROOT / spec_path, root=ROOT)
    spec["montecarlo"] = None
    spec["dials"]["cost_multiplier"] = [1]
    stored = json.loads((ROOT / "results" / f"grid-{exp}.json").read_text())["results"]
    caps = []
    orig = grid._weekly_curve

    def grab(curve, bcurve, ledger):          # capture the daily curve the engine just produced
        held, fills = {}, {}
        for r in ledger:
            if r["kind"] == "fill":
                fills.setdefault(r["payload"]["date"], []).append(r["payload"])
        hold = []
        for p in curve:
            for f in fills.get(p.date.isoformat(), []):
                q = held.get(f["symbol"], 0.0) + (f["qty"] if f["side"] == "buy" else -f["qty"])
                held[f["symbol"]] = q if q > 1e-9 else 0.0
            hold.append("+".join(sorted(s for s, q in held.items() if q > 0)) or "cash")
        caps.append(([p.date for p in curve], [p.equity for p in curve], hold))
        return []

    grid._weekly_curve = grab
    try:
        results = grid.run_grid(spec, keep_curves=True)["results"]   # one combo at a time inside
    finally:
        grid._weekly_curve = orig
    out = []
    for res, cp in zip(results, caps):
        m = next(s["metrics"] for s in stored if s["combo"] == res["combo"])
        for k in ("total_return", "max_drawdown"):
            if abs(res["metrics"][k] - m[k]) > 1e-9:
                raise SystemExit(f"MISMATCH {exp} {res['combo']} {k}: {res['metrics'][k]} vs {m[k]}")
        out.append((res["combo"], res["metrics"], *cp))
    return out


def bars_close(path, dates):
    from engine.data import load_tuning_bars          # clamped at 2024-12-02 (ADR-0039)
    close = {b.date: b.close for b in load_tuning_bars(str(ROOT / path), symbol="X")}
    base = close[dates[0]]
    return [close[d] / base for d in dates]


def label(c):
    s = c["strategy"] if c["strategy"] == "buyhold" else f"{c['strategy']}{c.get('months', c.get('weeks'))}"
    return f"{c['symbol']} {s}" + (f">{c['out']}" if "out" in c else "")


# ---------- analysis ----------
def part1(dates, eq, hold, spy, qqq):
    sr_, spy_r, qqq_r = rets(eq), rets(spy), rets(qqq)
    in_mkt = [h == "QQQ" for h in hold]
    sw = sum(1 for i in range(1, len(hold)) if hold[i] != hold[i - 1])
    bs, as_, cs = ols(sr_, spy_r)
    bq, aq, cq = ols(sr_, qqq_r)
    mkey = lambda d: (d.year, d.month)
    sm, bm = period_returns(dates, eq, mkey), period_returns(dates, spy, mkey)
    keys = sorted(sm)
    up, dn = capture([sm[k] for k in keys], [bm[k] for k in keys])
    ykey = lambda d: d.year
    ys, yb, yq = (period_returns(dates, v, ykey) for v in (eq, spy, qqq))
    crisis = []
    for a, b in CRISES:
        a_, b_ = date.fromisoformat(a), date.fromisoformat(b)
        crisis.append({"window": f"{a}..{b}", "strategy": window_return(dates, eq, a_, b_),
                       "spy": window_return(dates, spy, a_, b_), "qqq": window_return(dates, qqq, a_, b_)})
    spy_tr, spy_dd = spy[-1] / spy[0] - 1, max_dd(spy)
    loo = []
    for y in sorted(ys):
        p = splice_year(dates, sr_, spy_r, y)
        tr, dd = p[-1] - 1, max_dd(p)
        loo.append({"year_replaced_by_spy": y, "total_return": tr, "max_drawdown": dd, "dd_ratio": dd / spy_dd,
                    "return_ok": tr >= spy_tr, "drawdown_ok": dd / spy_dd <= 0.75,
                    "gate_pass": tr >= spy_tr and dd / spy_dd <= 0.75})
    return {"time_in_market_pct": 100 * mean(in_mkt), "switches": sw, "days": len(dates),
            "beta_vs_spy": bs, "alpha_daily_vs_spy": as_, "corr_vs_spy": cs,
            "beta_vs_qqq": bq, "alpha_daily_vs_qqq": aq, "corr_vs_qqq": cq,
            "up_capture_vs_spy_monthly": up, "down_capture_vs_spy_monthly": dn, "months": len(keys),
            "calendar_years": {str(y): {"strategy": ys[y], "spy": yb[y], "qqq": yq[y]} for y in sorted(ys)},
            "crisis_windows": crisis,
            "totals": {"strategy": eq[-1] / eq[0] - 1, "spy": spy_tr, "qqq": qqq[-1] / qqq[0] - 1,
                       "strategy_max_dd": max_dd(eq), "spy_max_dd": spy_dd, "qqq_max_dd": max_dd(qqq)},
            "leave_one_year_out": loo}


def part2(trials, spy_r, n_attempts, focus=None):
    labels = [t["label"] for t in trials]
    R = [t["rets"] for t in trials]
    T = len(R[0])
    srs = [sharpe(r) for r in R]
    best = max(range(len(R)), key=lambda i: srs[i])
    sk, ku = skew_kurt(R[best])
    var = sd(srs) ** 2
    spy_sr = sharpe(spy_r)
    out = {"n_trials": len(R), "n_unique_curves": len({tuple(r) for r in R}), "T_days": T,
           "trials": [{"id": t["exp"], "label": t["label"], "sharpe_ann": srs[i] * math.sqrt(252),
                       "total_return": t["metrics"]["total_return"]} for i, t in enumerate(trials)],
           "spy_sharpe_ann": spy_sr * math.sqrt(252), "best": labels[best], "best_exp": trials[best]["exp"],
           "best_sharpe_ann": srs[best] * math.sqrt(252), "best_skew": sk, "best_kurtosis": ku,
           "var_trial_sharpes_daily": var, "psr_vs_zero": psr(srs[best], 0.0, T, sk, ku),
           "psr_vs_spy": psr(srs[best], spy_sr, T, sk, ku), "dsr": {}}
    for n in (n_attempts, len(R)):
        e = expected_max_sharpe(var, n)
        out["dsr"][f"N={n}"] = {"expected_max_sharpe_ann": e * math.sqrt(252), "dsr": psr(srs[best], e, T, sk, ku)}
    if focus is not None:                     # same tests for the gate-passing trial (run 0010 QQQ weekly 26)
        i = trials.index(focus)
        fs, fk = skew_kurt(R[i])
        out["focus"] = {"label": f"{focus['exp']} {focus['label']}", "sharpe_ann": srs[i] * math.sqrt(252),
                        "skew": fs, "kurtosis": fk, "psr_vs_spy": psr(srs[i], spy_sr, T, fs, fk),
                        "dsr": {f"N={n}": psr(srs[i], expected_max_sharpe(var, n), T, fs, fk)
                                for n in (n_attempts, len(R))}}
    out["cscv"] = cscv(R, 16)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(ROOT / "results" / "analysis-checkin2.json"))
    a = ap.parse_args(argv)
    trials, target = [], None
    for exp, spec in RUNS:
        for combo, metrics, dates, eq, hold in rerun(exp, spec):
            trials.append({"exp": exp, "combo": combo, "metrics": metrics, "label": label(combo),
                           "dates": dates, "eq": eq, "hold": hold, "rets": rets(eq)})
            if exp == TARGET[0] and combo == TARGET[1]:
                target = trials[-1]
    d0, d1 = trials[0]["dates"][0], trials[0]["dates"][-1]
    assert all(t["dates"] == trials[0]["dates"] for t in trials), "trial date axes differ"
    dates = target["dates"]
    spy, qqq = bars_close("data/verified/spy_daily.csv", dates), bars_close("data/verified/qqq_daily.csv", dates)
    if abs((spy[-1] - 1) - target["metrics"]["benchmark_total_return"]) > 1e-9:
        raise SystemExit("SPY buy-and-hold does not match stored benchmark")
    res = {"window": [d0.isoformat(), d1.isoformat()], "holdout_untouched": d1 <= date(2024, 12, 2),
           "verified_against_stored": [t["exp"] + " " + t["label"] for t in trials],
           "part1": part1(dates, target["eq"], target["hold"], spy, qqq),
           "part2": part2(trials, rets(spy), 143, target)}
    Path(a.out).write_text(json.dumps(res, indent=1))
    p1, p2 = res["part1"], res["part2"]
    t = p1["totals"]
    print(f"QQQ w26: in market {p1['time_in_market_pct']:.0f}% of days, {p1['switches']} switches; "
          f"return {t['strategy']:.1%} vs SPY {t['spy']:.1%}, QQQ {t['qqq']:.1%}")
    print(f"beta SPY {p1['beta_vs_spy']:.2f} QQQ {p1['beta_vs_qqq']:.2f}; capture up {p1['up_capture_vs_spy_monthly']:.2f} "
          f"down {p1['down_capture_vs_spy_monthly']:.2f}")
    l22 = next(x for x in p1["leave_one_year_out"] if x["year_replaced_by_spy"] == 2022)
    print(f"2022 replaced by SPY: return {l22['total_return']:.1%}, dd ratio {l22['dd_ratio']:.2f}, gate_pass {l22['gate_pass']}")
    print(f"{p2['n_trials']} trials; best {p2['best']} ({p2['best_exp']}) SR {p2['best_sharpe_ann']:.2f} vs SPY {p2['spy_sharpe_ann']:.2f}; "
          f"PSR>SPY {p2['psr_vs_spy']:.2f}; DSR " + ", ".join(f"{k}: {v['dsr']:.2f}" for k, v in p2["dsr"].items())
          + f"; PBO {p2['cscv']['pbo']:.2f}, median logit {p2['cscv']['median_logit']:.2f}")
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
