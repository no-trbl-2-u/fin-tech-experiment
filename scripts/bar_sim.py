"""A seeded simulation of the daily loop's evidence bar as coded (plan/25, chunks 25.4 and 25.5; D50 to D53).

It measures the bar in `scripts/loop_decision.py` (ADR-0036) and changes nothing: no threshold, no limb, no rule.

  python3 scripts/bar_sim.py --out results/analysis-bar-sim-2026-12-09 --date 2026-12-09 --run ci
  python3 scripts/bar_sim.py --out results/analysis-bar-sim-2026-12-09 --date 2026-12-09 --run full --paths 20000

What is here:
- a seeded generator of synthetic forward curves: Gaussian daily returns at 15% yearly volatility, every rule
  correlated with every other through one common factor, equity from $2,000 rounded to cents (as forward_sim);
- `vec_pass`, a numpy copy of `loop_decision.evidence` for the first change (no change logged, the never-change
  shadow is the rule in force, no fragile mark), which gives the pass of every (path, candidate, session) point
  at once. `tests/test_bar_sim.py` shows it equal to the real function point by point, so an edit to the bar
  breaks the test and the copy cannot drift silently;
- `real_evidence`, the real function on the same curves, for the pins that must go through it;
- the cells, bounds and run of chunk 25.5.

A session is a curve point: session t means the forward file holds t curve points (t - 1 daily returns). The
loop passes on session t when ANY candidate passes the six limbs on it (it may re-run with another --after after
a refusal). Raw output goes under results/analysis-bar-sim-<date>/, never a top-level results/NNNN-*.json, so
`engine.trials.from_results_dir` does not count it into N (D53). Synthetic returns only: no file under data/, no
network, nothing from the holdout. Standard library and numpy.
"""
import argparse
import json
import math
import sys
import zlib
from datetime import date, timedelta
from pathlib import Path
from statistics import NormalDist

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import loop_decision as ld  # noqa: E402
from engine import overfit  # noqa: E402

ND = NormalDist()
SEED = 20261208                  # the CI seed (D51)
VOL_YR = 0.15                    # yearly volatility of every rule
DAYS = 252                       # trading days in the yearly figures
CAPITAL = 2000.0                 # forward_sim's starting slice
BATCH = 250                      # paths drawn at a time; part of the seeded stream, so never changed quietly
NEVER = 10 ** 9                  # "no pass on any session"

# The bar's numbers are read from the real module, never copied.
DSR_BAR = ld.DSR_BAR
MIN_SESSIONS = ld.MIN_CHALLENGER_SESSIONS
MIN_DWELL = ld.MIN_DWELL

INCUMBENT = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}   # the rule in force = the shadow


def cand_rule(i):
    """The i-th candidate's rule (0-based): distinct valid paper rules, so each has its own curve."""
    return {"symbol": "SPY", "strategy": "trend_weekly", "weeks": 10 + i}


def sessions(n, start=date(2026, 12, 3)):
    """`n` weekday dates as ISO strings."""
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def rng_for(name, extra=0, seed=SEED):
    """A generator for a named cell: one seed, one stream per cell name (stable across runs)."""
    return np.random.default_rng([seed, extra, zlib.crc32(name.encode())])


def gen_equity(rng, paths, sharpes, rho, points, cents=True):
    """(paths, M, points) equity curves, M = len(sharpes); series 0 is the rule in force.

    Daily return of series i = Sharpe_i / 252 * sd_d + sd_d * (sqrt(rho) * common + sqrt(1 - rho) * own), with
    sd_d = 15% / sqrt(252): every pair has correlation rho. Curves start at $2,000 and are rounded to cents.
    Drawn in batches of BATCH paths, so the stream does not depend on the memory available. `cents=False`
    keeps the curves unrounded (a lead of 1e-9 a day does not survive rounding to cents)."""
    m, n = len(sharpes), points - 1
    sd_d = VOL_YR / math.sqrt(DAYS)
    mu = np.asarray(sharpes, float)[None, :, None] * sd_d / math.sqrt(DAYS)
    out, left = [], paths
    while left:
        b = min(BATCH, left)
        common = rng.standard_normal((b, 1, n))
        own = rng.standard_normal((b, m, n))
        z = math.sqrt(rho) * common + math.sqrt(1 - rho) * own
        r = mu + sd_d * z
        eq = np.empty((b, m, points))
        eq[:, :, 0] = CAPITAL
        eq[:, :, 1:] = CAPITAL * np.cumprod(1 + r, axis=2)
        out.append(np.round(eq, 2) if cents else eq)
        left -= b
    return np.concatenate(out)


# --- the vectorised copy of loop_decision.evidence (first change) ---------------------------------------------

def _emax_coef(n_trials):
    g = overfit.EULER
    return (1 - g) * ND.inv_cdf(1 - 1 / n_trials) + g * ND.inv_cdf(1 - 1 / (n_trials * math.e))


def _stats(eq):
    """Per (path, rule, n) Sharpe, skew, kurtosis, sd and the spread's variance, n = 1 .. points - 1 returns.
    Cumulative sums of the returns less each series' first return (shift-invariant moments, so no cancellation)."""
    r = eq[:, :, 1:] / eq[:, :, :-1] - 1
    c = r[:, :, :1]
    x = r - c
    n = np.arange(1, r.shape[2] + 1, dtype=float)
    s1, s2 = np.cumsum(x, 2), np.cumsum(x * x, 2)
    s3, s4 = np.cumsum(x ** 3, 2), np.cumsum(x ** 4, 2)
    with np.errstate(divide="ignore", invalid="ignore"):
        mx = s1 / n
        sd = np.sqrt(np.maximum((s2 - s1 * mx) / (n - 1), 0.0))
        sr = np.where(sd > 0, (mx + c) / sd, 0.0)
        m2 = s2 / n - mx ** 2
        m3 = s3 / n - 3 * mx * s2 / n + 2 * mx ** 3
        m4 = s4 / n - 4 * mx * s3 / n + 6 * mx ** 2 * s2 / n - 3 * mx ** 4
        sk, ku = m3 / m2 ** 1.5, m4 / m2 ** 2
        var_sr = np.var(sr, axis=1, ddof=1)               # the spread of the Sharpes of every rule in the file
    return {"n": n, "sd": sd, "sr": sr, "sk": sk, "ku": ku, "var_sr": var_sr}


def vec_pass(eq, ns, bar=None, limbs=False):
    """{N: bool array (paths, K, points + 1)}: the six limbs of the real bar, for candidate j+1 on session t = the
    last axis' index (curve points; 0 and 1 never pass).

    `eq` is (paths, 1 + K, points), series 0 the rule in force and the shadow. Limbs: 1 at least MIN_SESSIONS
    curve points; 2 at least MIN_DWELL forward sessions since the (absent) last change; 3 no change in the last
    20 (none logged); 4 the challenger's Deflated Sharpe at N, the Sharpes of all rules spreading the bar, at
    least `bar` (default the real DSR_BAR); 5 its return over the sessions strictly above the shadow's; 6 the
    fragile mark is False. With limbs=True the result is {N: {"passed", "dsr", "shadow", "gate"}} for tests.

    Where the Deflated Sharpe sits within 1e-9 of the bar in z, the real `NormalDist.cdf` decides."""
    bar = DSR_BAR if bar is None else bar
    paths, m, points = eq.shape
    st = _stats(eq)
    n, sd, sr, sk, ku = st["n"], st["sd"], st["sr"], st["sk"], st["ku"]
    zbar = ND.inv_cdf(bar)
    with np.errstate(divide="ignore", invalid="ignore"):
        den = 1 - sk * sr + (ku - 1) / 4 * sr ** 2
        usable = (n >= 3) & (sd > 0) & (den > 0)
        cum = eq[:, :, 1:] / eq[:, :, :1] - 1
    shadow = cum[:, 1:, :] > cum[:, :1, :]
    gate = np.zeros(points + 1, bool)
    gate[max(MIN_SESSIONS, MIN_DWELL):] = True
    out = {}
    for big_n in ns:
        with np.errstate(divide="ignore", invalid="ignore"):
            emax = np.sqrt(st["var_sr"]) * _emax_coef(big_n)
            z = (sr - emax[:, None, :]) * np.sqrt(n - 1) / np.sqrt(den)
        ok = usable & (z >= zbar)
        near = usable & (np.abs(z - zbar) < 1e-9)
        for idx in zip(*np.nonzero(near)):
            ok[idx] = ND.cdf(float(z[idx])) >= bar
        dsr_ok = ok[:, 1:, :]
        dsr_full = np.zeros((paths, m - 1, points + 1), bool)    # axis t = number of curve points, 0 .. points
        shadow_full = np.zeros_like(dsr_full)
        dsr_full[:, :, 2:] = dsr_ok
        shadow_full[:, :, 2:] = shadow
        passed = dsr_full & shadow_full & gate[None, None, :]
        out[big_n] = {"passed": passed, "dsr": dsr_full, "shadow": shadow_full, "gate": gate} if limbs else passed
    return out


def first_pass(passed):
    """(paths,) first session at which any candidate passes, NEVER if none (the loop changes then)."""
    any_ok = passed.any(axis=1)                                   # (paths, points + 1)
    hit = any_ok.any(axis=1)
    return np.where(hit, any_ok.argmax(axis=1), NEVER)


# --- the real function on the same curves -----------------------------------------------------------------------

def _curves(path_eq):
    dates = sessions(path_eq.shape[1])
    return dates, [[[dates[k], float(path_eq[i, k])] for k in range(path_eq.shape[1])] for i in range(path_eq.shape[0])]


def forward_doc(curves, t):
    """A forward file as forward_sim writes it (the keys evidence() reads), the first `t` points of each curve.
    Series 0 is the rule in force and the shadow; `fragile` is False for every rule."""
    res = [{"rule": INCUMBENT if i == 0 else cand_rule(i - 1), "current": i == 0, "fragile": False,
            "curve": c[:t]} for i, c in enumerate(curves)]
    return {"forward_start": curves[0][0][0], "last_date": curves[0][t - 1][0], "days": t, "benchmark": "SPY",
            "benchmark_curve": curves[0][:t], "results": res, "shadow": {"rule": INCUMBENT, "curve": curves[0][:t]}}


def forward_doc_from_returns(returns, shadow_returns=None):
    """A forward file from lists of daily returns (series 0 the rule in force), curves unrounded."""
    def curve(r, dates):
        eq = CAPITAL * np.concatenate([[1.0], np.cumprod(1 + np.asarray(r, float))])
        return [[d, float(e)] for d, e in zip(dates, eq)]
    dates = sessions(len(returns[0]) + 1)
    curves = [curve(r, dates) for r in returns]
    doc = forward_doc(curves, len(dates))
    if shadow_returns is not None:
        doc["shadow"] = {"rule": INCUMBENT, "curve": curve(shadow_returns, dates)}
    return doc


def real_evidence(path_eq, t, j, n_trials, _cache={}):
    """The real `loop_decision.evidence` for candidate j (1-based) on session t of one path (M, points)."""
    key = id(path_eq)
    if _cache.get("key") != key or _cache.get("arr") is not path_eq:
        _cache.update(key=key, arr=path_eq, built=_curves(path_eq))
    _, curves = _cache["built"]
    return ld.evidence([], INCUMBENT, cand_rule(j - 1), forward_doc(curves, t),
                       {"n": n_trials, "effective": n_trials})


# --- the cells, rates and bounds of chunk 25.5 (D51, D52) ----------------------------------------------------------

LOOKS = (60, 250, 500)           # sessions: the daily looks the rate is read at
HORIZON = 500                    # curve points simulated
Z999 = ND.inv_cdf(1 - 0.0005)    # two-sided 99.9% band
MAX_BAND = 0.04                  # a bound is at most 4 points each side of the reference rate (D52)

# name: (rule in force's yearly Sharpe, [candidates' yearly Sharpes], correlation). The edge candidate is last.
CI_PATHS = 1500                  # paths a CI cell runs; the recorded full run uses more
CI_CELLS = {
    "null_K1_r05": (0.7, [0.7], 0.5),
    "null_K5_r09": (0.7, [0.7] * 5, 0.9),
    "edge_K1_r05": (0.7, [1.0], 0.5),
    "edge_K5_r05": (0.7, [0.7] * 4 + [1.0], 0.5),
    "worse_K1_r05": (0.7, [0.5], 0.5),
}


def ns_for(k):
    """N as coded for an empty registry (K + 1) and the registry's today (168)."""
    return [k + 1, 168]


def band(ref, paths, cap=MAX_BAND):
    """Half-width of the bound around a reference rate: the 99.9% binomial band at `paths`, at most `cap`
    (4 points, D52)."""
    return min(Z999 * math.sqrt(ref * (1 - ref) / paths), cap)


def wilson(k, n, z=1.96):
    """Wilson 95% interval of k in n, as fractions."""
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def run_cell(name, inc, cands, rho, paths, bar=None, ns=None, seed=SEED, horizon=HORIZON, looks=LOOKS):
    """Rates of one cell through the vectorised copy. Rows are per N: for each look L, `change` (the loop
    changes by session L: any candidate has passed), `single` (the loop would change if it looked only on session
    L) and, with an edge candidate, `edge` (the edge candidate, the last, has passed by session L)."""
    k = len(cands)
    ns = ns or ns_for(k)
    eq = gen_equity(rng_for(name, seed=seed), paths, [inc] + cands, rho, horizon)
    counts = {n_: {L: {"change": 0, "single": 0, "edge": 0} for L in looks} for n_ in ns}
    for lo in range(0, paths, BATCH):
        oks = vec_pass(eq[lo:lo + BATCH], ns, bar)
        for big_n, ok in oks.items():
            anyp = ok.any(axis=1)                                   # (b, points + 1)
            first = np.where(anyp.any(axis=1), anyp.argmax(axis=1), NEVER)
            edge_first = np.where(ok[:, -1, :].any(axis=1), ok[:, -1, :].argmax(axis=1), NEVER)
            for L in looks:
                counts[big_n][L]["change"] += int((first <= L).sum())
                counts[big_n][L]["single"] += int(anyp[:, L].sum())
                counts[big_n][L]["edge"] += int((edge_first <= L).sum())
    rows = []
    for big_n in ns:
        row = {"cell": name, "inc_sharpe": inc, "cand_sharpes": cands, "rho": rho, "K": k, "N": big_n,
               "paths": paths, "bar": DSR_BAR if bar is None else bar}
        for L in looks:
            for kind, c in counts[big_n][L].items():
                lo_, hi_ = wilson(c, paths)
                row[f"{kind}_by_{L}"] = {"count": c, "rate": c / paths, "ci95": [round(lo_, 5), round(hi_, 5)]}
        rows.append(row)
    return rows


def gen_near_clone(rng, paths, sharpe, points, lead=0.0, noise=0.0, cents=False):
    """(paths, 2, points): the rule in force and a near-clone of it: the same daily returns plus `lead` a day
    plus own noise of sd `noise` a day. Unrounded by default: a lead of 1e-9 a day is lost to cents."""
    n = points - 1
    sd_d = VOL_YR / math.sqrt(DAYS)
    r0 = sharpe * sd_d / math.sqrt(DAYS) + sd_d * rng.standard_normal((paths, 1, n))
    r1 = r0 + lead + noise * rng.standard_normal((paths, 1, n))
    r = np.concatenate([r0, r1], axis=1)
    eq = np.empty((paths, 2, points))
    eq[:, :, 0] = CAPITAL
    eq[:, :, 1:] = CAPITAL * np.cumprod(1 + r, axis=2)
    return np.round(eq, 2) if cents else eq


def rates_of(eq, big_n, bar=None, looks=LOOKS):
    """{"change": {L: rate}, "single": {L: rate}, "beats_shadow": {L: rate}} of an equity array through the copy,
    for one N. `beats_shadow` is the share of paths on which the challenger's return has been strictly above the
    shadow's on some session up to L (limb 5 alone, whatever the other limbs say)."""
    paths = eq.shape[0]
    ch = {L: 0 for L in looks}
    one = {L: 0 for L in looks}
    sh = {L: 0 for L in looks}
    for lo in range(0, paths, BATCH):
        res = vec_pass(eq[lo:lo + BATCH], [big_n], bar, limbs=True)[big_n]
        ok, shadow = res["passed"], res["shadow"]
        anyp = ok.any(axis=1)
        first = np.where(anyp.any(axis=1), anyp.argmax(axis=1), NEVER)
        for L in looks:
            ch[L] += int((first <= L).sum())
            one[L] += int(anyp[:, L].sum())
            sh[L] += int(shadow[:, 0, :L + 1].any(axis=1).sum())
    return {"change": {L: ch[L] / paths for L in looks}, "single": {L: one[L] / paths for L in looks},
            "beats_shadow": {L: sh[L] / paths for L in looks}}


# --- the pins through the real evidence() (A10): a stride of looks keeps the real calls few --------------------------

A10_LOOKS = tuple(range(60, 251, 10))      # sessions the real function is asked on: every 10 from 60 to 250
A10_PATHS = 150                            # paths the test runs through the real function
A10_NS = (2, 168)


def a10_cells(paths):
    """Equity arrays (paths, 2, 251) of the SIM-B and SIM-E cells, K = 1, correlation 0.5. A clone, a worse and a
    better candidate share one stream (common random numbers), so they differ only in their yearly Sharpe
    (0.7, 0.5 and 1.0 against the rule in force at 0.7). `near` is the rule in force plus 1e-9 a day, unrounded."""
    pair = lambda cand: gen_equity(rng_for("a10_pair"), paths, [0.7, cand], 0.5, 251)
    return {"clone": pair(0.7), "worse": pair(0.5), "better": pair(1.0),
            "near_clone": gen_near_clone(rng_for("a10_near"), paths, 0.7, 251, lead=1e-9)}


def strided_pass(eq, big_n, looks=A10_LOOKS, real=False):
    """(paths,) True where candidate 1 passes on any of `looks`: by the copy, or with real=True by the real function."""
    if not real:
        return vec_pass(eq, [big_n])[big_n][:, 0, :][:, list(looks)].any(axis=1)
    return np.array([any(real_evidence(eq[p], t, 1, big_n)["passed"] for t in looks) for p in range(eq.shape[0])])


NEAR_KINDS = (("lead_1e-9_unrounded", {"lead": 1e-9}),
              ("noise_1e-4_cents", {"noise": 1e-4, "cents": True}),
              ("lead_1e-9_cents", {"lead": 1e-9, "cents": True}))


def near_clone_rows(paths, seed=SEED, kinds=NEAR_KINDS):
    """Rows of nearclone.json: the near-clone kinds at both Sharpes of the rule in force and both N."""
    near = []
    for label, kw in kinds:
        for inc in (0.0, 0.7):
            eq = gen_near_clone(rng_for(f"nearclone_{label}_{inc}", seed=seed), paths, inc, HORIZON, **kw)
            for big_n in (2, 168):
                rt = rates_of(eq, big_n)
                near.append({"kind": label, "inc_sharpe": inc, "N": big_n, "paths": paths,
                             **{f"change_by_{L}": round(rt["change"][L], 5) for L in LOOKS},
                             **{f"single_by_{L}": round(rt["single"][L], 5) for L in LOOKS},
                             **{f"beats_shadow_by_{L}": round(rt["beats_shadow"][L], 5) for L in LOOKS}})
    return near


def grid_cells():
    """The overnight grid (SIM-A): every rule at yearly Sharpe 0 or 0.7, K of 1, 5 and 20, five correlations."""
    return {f"grid_S{s}_K{k}_r{str(r).replace('.', '')}": (s, [s] * k, r)
            for s in (0.0, 0.7) for k in (1, 5, 20) for r in (0.0, 0.5, 0.9, 0.99)}


SWEEP_ADVANTAGES = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0)


def sweep(paths, seed=SEED):
    """Power by 252 sessions of one edge candidate (K = 1) as the yearly Sharpe advantage grows (SIM-B)."""
    rows = []
    for inc in (0.0, 0.7):
        for rho in (0.0, 0.5, 0.9):
            for adv in SWEEP_ADVANTAGES:
                name = f"sweep_S{inc}_r{rho}_a{adv}"
                eq = gen_equity(rng_for(name, seed=seed), paths, [inc, inc + adv], rho, 252)
                for big_n in (2, 168):
                    ok = np.concatenate([vec_pass(eq[lo:lo + BATCH], [big_n])[big_n][:, 0, :].any(axis=1)
                                         for lo in range(0, paths, BATCH)])
                    rows.append({"inc_sharpe": inc, "rho": rho, "advantage": adv, "N": big_n, "paths": paths,
                                 "pass_by_252": round(float(ok.mean()), 5)})
    for inc in (0.0, 0.7):
        for rho in (0.0, 0.5, 0.9):
            for big_n in (2, 168):
                hit = [r["advantage"] for r in rows if r["inc_sharpe"] == inc and r["rho"] == rho
                       and r["N"] == big_n and r["pass_by_252"] >= 0.8]
                rows.append({"inc_sharpe": inc, "rho": rho, "N": big_n,
                             "smallest_advantage_with_80pct_power_by_252": min(hit) if hit else None})
    return rows


def _dump(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
        f.write("\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, help="folder for the raw output, results/analysis-bar-sim-<date>/")
    ap.add_argument("--date", required=True, help="the run's date, YYYY-MM-DD (recorded in run.json)")
    ap.add_argument("--run", choices=("ci", "full", "a10"), default="ci",
                    help="ci: the CI cells; full: everything recorded; a10: the strided reference for the real-function pins")
    ap.add_argument("--paths", type=int, default=CI_PATHS, help="paths per CI cell")
    ap.add_argument("--grid-paths", type=int, default=10000, help="full run: paths per cell of the overnight grid")
    ap.add_argument("--seed", type=int, default=SEED)
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.parent.name != "results" or not out.name.startswith("analysis-bar-sim-"):
        ap.error("--out must be results/analysis-bar-sim-<date>/ so engine.trials does not count it (D53)")
    out.mkdir(parents=True, exist_ok=True)
    meta = {"date": a.date, "seed": a.seed, "run": a.run, "ci_paths": a.paths, "grid_paths": a.grid_paths,
            "bar": DSR_BAR, "min_sessions": MIN_SESSIONS, "min_dwell": MIN_DWELL, "horizon": HORIZON,
            "looks": list(LOOKS), "batch": BATCH, "vol_yr": VOL_YR, "numpy": np.__version__,
            "python": sys.version.split()[0]}
    _dump(out / "run.json" if a.run != "a10" else out / "run_a10.json", meta)
    if a.run == "a10":
        ref = {"looks": list(A10_LOOKS), "paths": a.paths, "rates": {}}
        for label, eq in a10_cells(a.paths).items():
            ref["rates"][label] = {str(n): float(strided_pass(eq, n).mean()) for n in A10_NS}
        _dump(out / "a10_reference.json", ref)
        print(f"bar_sim: strided reference at {a.paths} paths -> {out}")
        return 0
    rows = [r for name, (i, c, rho) in CI_CELLS.items() for r in run_cell(name, i, c, rho, a.paths, seed=a.seed)]
    _dump(out / ("ci_cells.json" if a.run == "ci" else "ci_cells_full.json"), rows)
    print(f"bar_sim: {len(rows)} CI rows at {a.paths} paths -> {out}")
    if a.run == "ci":
        return 0
    bar90 = [r for name, (i, c, rho) in CI_CELLS.items()
             for r in run_cell(name, i, c, rho, a.paths, bar=0.90, seed=a.seed)]
    _dump(out / "ci_cells_bar090.json", bar90)
    print("bar_sim: the copy with the bar at 0.90 done")
    grid = [r for name, (i, c, rho) in grid_cells().items()
            for r in run_cell(name, i, c, rho, a.grid_paths, seed=a.seed)]
    _dump(out / "grid.json", grid)
    print(f"bar_sim: grid {len(grid)} rows at {a.grid_paths} paths")
    _dump(out / "sweep.json", sweep(max(2000, a.paths // 4), a.seed))
    print("bar_sim: power sweep done")
    _dump(out / "nearclone.json", near_clone_rows(a.paths, a.seed))
    print("bar_sim: near-clones done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
