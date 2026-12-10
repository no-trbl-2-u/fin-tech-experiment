"""The paired-test measurement (plan/21, chunk 21.3): a peeking loop with the change budget, today's bar and the
paired test side by side on the same simulated returns, seeded. An analysis, not a gate: nothing in the loop's
decision step reads it (ADR-0036 stands), no rule is tried on real data, the attempt count does not move.

For each recipe (grw, block_shuffle: scripts/paired_paths.py) and path it simulates the eight candidates' daily
returns once, at the longest horizon, over a synthetic history as long as the tuning window and then the forward
sessions. Known-edge cells add a constant daily excess (yearly edge / 252) to one randomly chosen challenger of the
same paths. A bar is looked at on every session from the 60th, the way the loop runs daily; the change budget of
ADR-0036 limbs 2 and 3 applies (the rule in force has been in place 20 sessions, one change per 20 sessions); a
passing challenger replaces the incumbent and the next comparison uses the new incumbent. The run is causal, so a
shorter horizon is read off the longer run: its changes are those that fall at or before it.

Plan/30 (chunk 30.2) adds, on the same paths, the paired test with the look boundary of engine.paired_bounds
(D129; one boundary per (m, horizon): the boundary needs the horizon's last look, so a corrected column is run once
per horizon, not read off the longest), the paired test with a minimum yearly lead d of 0.2 (D135), the scaled
difference's t read as a z through engine.paired.t_to_z against the same boundary (D133), `m` = K, the number of
challengers (D131), a size check of the boundary on Gaussian walks, and `pick_default`, the absolute check that
picks the default statistic (D132).

Plan/30 (chunk 30.3) adds H = 504, a sweep of yearly Sharpe leads (LEAD_SWEEP, a constant daily return of lead times
the challenger's daily sd on that path over sqrt(252) added to one randomly chosen challenger), the smallest lead
with 80% power per recipe, horizon and bar by linear interpolation between the bracketing sweep points ("at most
0.25", "none up to 3.0"), the one-look floor beside it (`one_look_floor`, BD's "A's form"), a worse-rule cell (one
challenger 0.2 of Sharpe below its no-edge self) with its adoption rate against a clone's (the same challenger on the
same paths with no edge), and a list of where spec 21's 2%, 5% and 10% edges fall below the smallest lead seen.

Bars, all through the same change loop (limbs 1 to 3 applied to every one, limbs 5 and 6 not simulated, so a
false-pass rate here is an upper bound on the full bar's):
  today        limb 4 alone: overfit.dsr_of of the challenger at N = 168 over the eight candidates' returns, bar 0.95
  paired_mM    engine.paired.paired_test, uncorrected for the daily looks, Bonferroni at m = M (1, 39, 168)
  scaled_mM    the challenger scaled to the incumbent's sd, a paired t on the daily difference (D133), at m = M
  a suffix _d0.2 gives the paired test a lead floor of 0.2 a year; _corr uses the look boundary for m = M and the
  horizon in place of the level 0.05 / M (the scaled difference's z, from t_to_z, is read against it)
Where several challengers pass on a session the best score takes it (DSR for today, the statistic for the others;
a tie goes to the lowest candidate index). The test uses the whole forward window since its start, after a change
too (a gap in the spec, logged in plan/pending/21.3.md).

Plan/30 (chunk 30.4) adds how autocorrelated the data and the rule differences are (the lag 1 to 21 sample
autocorrelations of SPY's and QQQ's daily returns on the tuning window, with the 1.96 / sqrt(n) band, and of the
challenger-minus-incumbent differences on the first `acf_paths` block-shuffled paths and on the AR cell; no rule is
run on real bars), an AR(1) cell (recipe `grw_ar1`: the grw returns of SPY and QQQ filtered to AR(1) with phi 0.1 and
the window's mean and volatility; a no-edge cell with every bar, outside the default's absolute check, D137), and the
bootstrap check of D138: on `boot_paths` paths of each no-edge cell, m = K, d = 0, looks every 20 sessions from the
60th and at H, a circular block bootstrap of the challenger's and the incumbent's returns together, blocks by
Politis and White (2004; D_CB = 4/3 g(0)^2, flat-top lag window, M = 2 m-hat, c = 2, K_N = max(5, sqrt(log10 n))) as the
larger of the two series' lengths, kept between 1 and n/3; the statistic is the observed daily Sharpe difference over
the sd of the resampled ones, read against the level's and the look boundary's z, beside Memmel's test on the same
paths and looks. It decides nothing.

Bars come only from `engine.data.load_tuning_bars` (via paired_paths.tuning_params), which clamps at 2024-12-02 and
refuses the sealed file and data/forward/ (ADR-0039): no bar after the cut reaches a generator. Seeded with strings
(`random.Random(f"{seed}/...")`), so a path does not depend on how many others ran. Standard library, numpy (the size check) and the engine.
"""
import argparse
import json
import math
import hashlib
import random
import re
import statistics
import sys
from functools import lru_cache
from pathlib import Path
from statistics import NormalDist

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import paired_paths as pp  # noqa: E402

from engine import loop_log, overfit, paper_rules  # noqa: E402
from engine.broker import load_costs  # noqa: E402
from engine.data import DataError  # noqa: E402
from engine.governor import load_limits  # noqa: E402
from engine.paired import paired_test, t_to_z  # noqa: E402
from engine.paired_bounds import spending_bounds  # noqa: E402

ND = NormalDist()
SEED = 20261208
PATHS, PATHS_NOEDGE = 1000, 4000
HORIZONS = (60, 126, 252, 504)
EDGES = (0.02, 0.05, 0.10)
MS = (1, 39, 168)              # K, the challengers in the cell, is added at the run (D131)
LEAD_SWEEP = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0)   # yearly Sharpe leads of the sweep (D136)
WORSE_LEAD = 0.2               # the worse rule is this far below its no-edge Sharpe (D136)
TARGET_POWER = 0.8
LEADS = (0.0, 0.2)             # the lead floors d the paired test is scored at (D135)
SIZE_WALKS = 200_000           # Gaussian walks per (H, m) in the boundary's size check (A3)
MAX_NOEDGE_RATE = 0.075        # D132: 1.5 times 0.05, read at m = K with the look boundary, on the point estimate
MEMMEL, SCALED = "memmel", "scaled_difference"
N_TRIALS = 168                 # the registry's lines: the N today's limb 4 uses
DSR_BAR = 0.95                 # ADR-0036 limb 4
ALPHA = 0.05
MIN_SESSIONS, MIN_DWELL = 60, 20     # ADR-0036 limbs 1 and 2 (limb 3: one change in 20 sessions is the same gap)
TRADING_DAYS = 252
Z95 = 1.959963984540054
LAGS = 21                      # the autocorrelation lags read (D137): a month of sessions
AR_PHI = 0.1                   # the AR(1) cell's coefficient on the asset returns (D137)
AR_RECIPE = "grw_ar1"
ACF_PATHS = 100                # block-shuffled paths (and AR-cell paths) whose rule differences are read (D137)
BOOT_PATHS, BOOT_RESAMPLES, BOOT_EVERY = 200, 500, 20     # the bootstrap check (D138)
KN_MIN, PW_C = 5, 2.0          # Politis and White (2004), p. 59: K_N = max(5, sqrt(log10 n)), c = 2
SCALED_BASIS = "scaled_difference_t"
SD_FLOOR = 1e-12
INCUMBENT = ROOT / "config" / "paper_rules.yaml"
LIMITS, COSTS = ROOT / "config" / "limits.yaml", ROOT / "config" / "costs.yaml"


def wilson(k, n, z=Z95):
    """The Wilson score interval (lo, hi) of k successes in n; (None, None) for n = 0."""
    if n <= 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def _betacf(a, b, x):
    """Continued fraction of the incomplete beta (modified Lentz)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 500):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return h


def _ibeta(a, b, x):
    """The regularised incomplete beta I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lead = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1) / (a + b + 2):
        return lead * _betacf(a, b, x) / a
    return 1 - lead * _betacf(b, a, 1 - x) / b


def t_sf(t, df):
    """P(T > t) for a Student t with `df` degrees of freedom."""
    tail = 0.5 * _ibeta(df / 2, 0.5, df / (df + t * t))
    return tail if t >= 0 else 1 - tail


def scaled_difference(challenger, incumbent, *, m, alpha=0.05):
    """Spec 21's second candidate (D133): the challenger scaled by sd(incumbent) / sd(challenger), a one-sided
    paired t on the daily difference, n - 1 degrees of freedom, level alpha / m. Returns {statistic (the t),
    p_value, n, m, passed, basis} or None when it cannot judge: unequal lengths, under 3 sessions, a non-finite
    return, no spread in either series, or a difference with a sd of 1e-12 or less (a copy). `m` has no default."""
    if isinstance(m, bool) or not isinstance(m, int):
        raise TypeError(f"m must be an int (the number of challengers tried), got {m!r}")
    if m < 1:
        raise ValueError(f"m must be at least 1, got {m}")
    n = len(challenger)
    if n != len(incumbent) or n < 3:
        return None
    if not all(math.isfinite(x) for x in challenger) or not all(math.isfinite(x) for x in incumbent):
        return None
    if max(challenger) == min(challenger) or max(incumbent) == min(incumbent):
        return None
    sa, sb = overfit.sd(challenger), overfit.sd(incumbent)
    if sa <= SD_FLOOR or sb <= SD_FLOOR:
        return None
    k = sb / sa
    d = [k * x - y for x, y in zip(challenger, incumbent)]
    sdd = overfit.sd(d)
    if sdd <= SD_FLOOR:
        return None
    t = overfit.mean(d) / (sdd / math.sqrt(n))
    p = t_sf(t, n - 1)
    return {"statistic": t, "p_value": p, "n": n, "m": m, "passed": p < alpha / m, "basis": SCALED_BASIS}


BAR_RE = re.compile(r"^(paired|scaled)_m(\d+)(_corr)?(?:_d([0-9.]+))?$")


def parse_bar(name):
    """(kind, m, corrected, d) of a bar name: today, paired_mM, scaled_mM, with _corr and _d<lead> suffixes."""
    if name == "today":
        return "today", None, False, 0.0
    mt = BAR_RE.match(name)
    if not mt:
        raise ValueError(f"not a bar name: {name!r}")
    return mt.group(1), int(mt.group(2)), bool(mt.group(3)), float(mt.group(4) or 0.0)


@lru_cache(maxsize=None)
def _bounds_cached(m, horizon):
    looks = list(range(MIN_SESSIONS - 1, horizon))
    return tuple(spending_bounds(ALPHA / m, looks))


def look_bounds(m, horizon):
    """{returns at the look: upper z boundary} for the daily looks of sessions 60 to `horizon` (session k reads
    k - 1 returns), at level 0.05 / m, by engine.paired_bounds.spending_bounds (D129). Cached."""
    looks = range(MIN_SESSIONS - 1, horizon)
    return dict(zip(looks, _bounds_cached(m, horizon)))


class PathBars:
    """The bars on one path's returns: `rets[i]` the daily returns of candidate i, same sessions. Each call reads
    the first `n` returns (a look at session n + 1) and returns a score when the bar passes, else None. One
    object serves every bar, so they read the very same numbers; results are cached by look and pair."""

    def __init__(self, rets, n_trials=N_TRIALS):
        self.rets, self.n_trials = rets, n_trials
        self._dsr, self._pt, self._st = {}, {}, {}

    def dsr(self, n, i):
        """Today's limb 4 value for candidate i at look n: overfit.dsr_of at N, the trials the eight candidates."""
        key = (n, i)
        if key not in self._dsr:
            self._dsr[key] = overfit.dsr_of(self.rets[i][:n], [r[:n] for r in self.rets], self.n_trials)
        return self._dsr[key]

    def todays(self, n, i, inc):
        v = self.dsr(n, i)
        return v if v is not None and v >= DSR_BAR else None

    def paired(self, n, i, inc, m, d=0.0, bound=None):
        """Memmel's statistic when the paired test (lead floor d) passes: uncorrected at level 0.05 / m, or, with a
        `bound` (the look's boundary), when the statistic is at or above it."""
        key = (n, i, inc, d)
        if key not in self._pt:
            self._pt[key] = paired_test(self.rets[i][:n], self.rets[inc][:n], m=1, min_lead_ann=d)
        r = self._pt[key]
        if r is None:
            return None
        ok = r["p_value"] < ALPHA / m if bound is None else r["statistic"] >= bound
        return r["statistic"] if ok else None

    def scaled(self, n, i, inc, m, bound=None):
        """The scaled difference's t when it passes: uncorrected at p < 0.05 / m (21.3), or, with a `bound`, when
        its z (t_to_z at n - 1 degrees of freedom, D133) is at or above it."""
        key = (n, i, inc)
        if key not in self._st:
            r = scaled_difference(self.rets[i][:n], self.rets[inc][:n], m=1)
            self._st[key] = None if r is None else (r, t_to_z(r["statistic"], n - 1))
        c = self._st[key]
        if c is None:
            return None
        r, z = c
        ok = r["p_value"] < ALPHA / m if bound is None else z >= bound
        return r["statistic"] if ok else None

    def bar(self, name, horizon=None):
        """The bar function (n, i, inc) -> score or None for a bar name. A `_corr` bar needs `horizon`: its look
        boundary is the horizon's."""
        kind, m, corr, d = parse_bar(name)
        if kind == "today":
            return self.todays
        if corr:
            if horizon is None:
                raise ValueError(f"{name} needs a horizon")
            bounds = look_bounds(m, horizon)
            if kind == "paired":
                return lambda n, i, inc: self.paired(n, i, inc, m, d, bounds[n])
            return lambda n, i, inc: self.scaled(n, i, inc, m, bounds[n])
        if kind == "paired":
            return lambda n, i, inc: self.paired(n, i, inc, m, d)
        return lambda n, i, inc: self.scaled(n, i, inc, m)


def run_peeks(n_cands, inc0, horizon, bar_fn, sessions=None):
    """The loop's daily peeks with the change budget: on every session k from 60 to `horizon` (a look at the
    first k - 1 returns), unless the rule in force has been in place under 20 sessions, each challenger is scored
    by `bar_fn(n, i, incumbent)` and the best passer replaces the incumbent. Returns [(k, new incumbent), ...].
    `sessions` (30.4) names the looks instead of every session from 60 to `horizon`."""
    inc, last, out = inc0, None, []
    for k in (range(MIN_SESSIONS, horizon + 1) if sessions is None else sessions):
        if last is not None and k - last < MIN_DWELL:
            continue
        best = None
        for i in range(n_cands):
            if i == inc:
                continue
            s = bar_fn(k - 1, i, inc)
            if s is not None and (best is None or s > best[0]):
                best = (s, i)
        if best is not None:
            inc, last = best[1], k
            out.append((k, inc))
    return out


def inject_edge(rets, idx, edge_ann):
    """A copy of `rets` with edge_ann / 252 a day added to candidate `idx`; the others are the same lists."""
    if not edge_ann:
        return list(rets)
    out = list(rets)
    out[idx] = [x + edge_ann / TRADING_DAYS for x in rets[idx]]
    return out


def inject_lead(rets, idx, lead):
    """A copy of `rets` with a yearly Sharpe lead added to candidate `idx` as a constant daily return of lead times
    the candidate's daily sd on this path over sqrt(252) (D136); a negative lead makes it worse. Others are shared."""
    if not lead:
        return list(rets)
    out = list(rets)
    add = lead * overfit.sd(rets[idx]) / math.sqrt(TRADING_DAYS)
    out[idx] = [x + add for x in rets[idx]]
    return out


def one_look_floor(n, rho, m, b=0.0):
    """BD's "A's form" of the smallest yearly Sharpe lead a single look at n returns sees with 80% power at level
    0.05 / m: the per-day delta solving delta = (z_{1 - 0.05/m} + z_{0.8}) sqrt(V / (n - 1)), V = 2 (1 - rho) +
    0.5 (a^2 + b^2 - 2 a b rho^2), a = b + delta, b the incumbent's daily Sharpe; returns delta sqrt(252), or None
    when n is too small for a solution."""
    if n < 3:
        return None
    nd = overfit.ND
    c = -nd.inv_cdf(ALPHA / m) + nd.inv_cdf(TARGET_POWER)

    def gap(delta):
        a = b + delta
        v = 2 * (1 - rho) + 0.5 * (a * a + b * b - 2 * a * b * rho * rho)
        return delta - c * math.sqrt(max(v, 0.0) / (n - 1))

    lo, hi = 0.0, 1.0
    while gap(hi) <= 0:
        hi *= 2
        if hi > 1e6:
            return None
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if gap(mid) <= 0 else (lo, mid)
    return hi * math.sqrt(TRADING_DAYS)


def smallest_lead(points, target=TARGET_POWER):
    """The smallest sweep lead with at least `target` power, by linear interpolation between the two sweep points
    whose power brackets it: a float, "at most <first lead>" when the first point already reaches it, or "none up
    to <last lead>" when none does. `points` is [(lead, power), ...] rising in lead."""
    pts = sorted(points)
    if not pts:
        return f"none up to {float(LEAD_SWEEP[-1])}"
    if pts[0][1] >= target:
        return f"at most {float(pts[0][0])}"
    for (l0, p0), (l1, p1) in zip(pts, pts[1:]):
        if p1 >= target:
            return l0 + (target - p0) * (l1 - l0) / (p1 - p0)
    return f"none up to {float(pts[-1][0])}"


def bar_names(ms=MS, ds=LEADS):
    """today, then per m: the paired test at each lead floor uncorrected and corrected, the scaled difference
    uncorrected and corrected (at d = 0 only: a Sharpe floor has no meaning for it, D133)."""
    out = ["today"]
    for m in ms:
        out += [f"paired_m{m}{'' if not d else f'_d{d:g}'}" for d in ds]
        out += [f"paired_m{m}_corr{'' if not d else f'_d{d:g}'}" for d in ds]
        out += [f"scaled_m{m}", f"scaled_m{m}_corr"]
    return out


def pick_default(rates, *, todays=None, cells=None, limit=MAX_NOEDGE_RATE):
    """The default statistic by the absolute check of D132: the first of Memmel's and the scaled difference whose
    no-edge any-change rate, read at m = K with the look boundary and d = 0 on the point estimate, is at most
    `limit` in every cell (every recipe, every horizon). `rates` is {"memmel": {cell: rate}, "scaled_difference":
    {cell: rate}}; with `cells` given, each must be present and not None. `todays` (today's bar's rates) is
    accepted and decides nothing. Returns "memmel", "scaled_difference" or None."""
    for name in (MEMMEL, SCALED):
        r = rates.get(name) or {}
        if not r:
            continue
        if cells is not None and any(r.get(c) is None for c in cells):
            continue
        if all(v is not None and v <= limit for v in r.values()):
            return name
    return None


def boundary_size(horizon, ms, *, walks, seed):
    """The look boundary's size: the share of `walks` Gaussian walks (n unit steps, looks at sessions 60 to
    `horizon`) whose z = S_n / sqrt(n) is at or above the boundary at some look, per m, against 0.05 / m. One
    walk set serves every m. Rows {horizon, m, alpha, walks, crossed, share, tolerance (4 binomial standard
    errors at alpha), within, seed}. Seeded from a hash of the run seed and the cell's name."""
    cell = f"{seed}/size/{horizon}"
    sub = int.from_bytes(hashlib.sha256(cell.encode()).digest()[:8], "big")
    rng = np.random.default_rng(sub)
    looks = np.arange(MIN_SESSIONS - 1, horizon)
    bounds = {m: np.array(_bounds_cached(m, horizon)) for m in ms}
    crossed = {m: 0 for m in ms}
    chunk = max(1, min(walks, 4_000_000 // horizon))
    done = 0
    sqrt_n = np.sqrt(looks)
    while done < walks:
        k = min(chunk, walks - done)
        z = np.cumsum(rng.standard_normal((k, horizon - 1)), axis=1)[:, looks - 1] / sqrt_n
        for m in ms:
            crossed[m] += int((z >= bounds[m]).any(axis=1).sum())
        done += k
    rows = []
    for m in ms:
        a = ALPHA / m
        tol = 4 * math.sqrt(a * (1 - a) / walks)
        share = crossed[m] / walks
        rows.append({"horizon": horizon, "m": m, "alpha": a, "walks": walks, "crossed": crossed[m], "share": share,
                     "tolerance": tol, "within": abs(share - a) <= tol, "seed": sub})
    return rows


class Tally:
    def __init__(self):
        self.paths = self.any = self.edge_any = self.edge_first = self.changes = 0
        self.first = []

    def add(self, changes, edge_idx):
        """`edge_idx`: the randomly chosen challenger (the one that holds the edge in an edge cell)."""
        self.paths += 1
        if changes:
            self.any += 1
            self.first.append(changes[0][0])
            self.edge_first += edge_idx is not None and changes[0][1] == edge_idx
            self.edge_any += edge_idx is not None and any(i == edge_idx for _, i in changes)
        self.changes += len(changes)

    def report(self, horizon, chosen_key=None):
        """`chosen_key` names how often the chosen challenger was adopted: "power" in an edge or lead cell,
        "worse_adopted" in the worse-rule cell, "chosen_adopted" in the cells with no edge."""
        def rate(k):
            lo, hi = wilson(k, self.paths)
            return {"k": k, "n": self.paths, "rate": k / self.paths if self.paths else None, "wilson95": [lo, hi]}
        out = {"any_change": rate(self.any),
               "median_first_pass": statistics.median(self.first) if self.first else None,
               "changes_per_year": self.changes / self.paths * TRADING_DAYS / horizon if self.paths else None}
        if chosen_key:
            out[chosen_key] = rate(self.edge_any)          # the chosen challenger was adopted at some change
            if chosen_key == "power":
                out["power_first"] = rate(self.edge_first)     # the first change on the path went to it
        return out


def _corr(x, y):
    mx, my = overfit.mean(x), overfit.mean(y)
    sx, sy = overfit.sd(x), overfit.sd(y)
    if sx <= 0 or sy <= 0:
        return 0.0
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (len(x) - 1) / (sx * sy)


def incumbent_index(rules, incumbent_path):
    key = loop_log.rule_key(paper_rules.read(incumbent_path))
    for i, r in enumerate(rules):
        if loop_log.rule_key(r) == key:
            return i
    raise ValueError(f"the incumbent in {incumbent_path} is not among the candidates")


CHOSEN_KEY = {"noedge": "chosen_adopted", "clone": "chosen_adopted", "edge": "power", "lead": "power",
              "worse": "worse_adopted"}


def _median(xs):
    return statistics.median(xs) if xs else None


def sweep_rows(tallies, recipes, horizons, names, leads, floors, ms):
    """One row per (recipe, horizon, bar): the sweep's powers, the smallest lead with 80% power and the one-look
    floor beside it (not for today's bar, which has no m)."""
    rows = []
    for recipe in recipes:
        for h in horizons:
            for nm in names:
                kind, m, corr, d = parse_bar(nm)
                pts = [(l, tallies[(recipe, h, "lead", l, nm)].report(h, "power")["power"]["rate"]) for l in leads
                       if (recipe, h, "lead", l, nm) in tallies]
                sm = smallest_lead(pts)
                fl = floors.get((recipe, h, m)) if m else None
                rows.append({"recipe": recipe, "horizon": h, "bar": nm, "m": m,
                             "correction": None if kind == "today" else ("corrected" if corr else "uncorrected"),
                             "d": d, "powers": [list(p) for p in pts],
                             "smallest_lead_80": sm if isinstance(sm, float) else None,
                             "smallest_lead_80_text": sm if isinstance(sm, str) else f"{sm:.4f}",
                             "one_look_floor": fl})
    return rows


def edge_reach(rows, edge_sharpe, recipes, horizons, edges):
    """For each spec 21 edge (a yearly return edge, taken to Sharpe by the challenger's yearly sd on the cell's
    paths, median), whether it is below the smallest lead with 80% power: True, False, or None when the sweep only
    says "at most <first lead>" and the edge is under it."""
    out = []
    for r in rows:
        for e in edges:
            es = edge_sharpe.get((r["recipe"], e))
            if es is None:
                continue
            if r["smallest_lead_80"] is not None:
                below = es < r["smallest_lead_80"]
            elif r["smallest_lead_80_text"].startswith("none"):
                below = True
            else:
                first = float(r["smallest_lead_80_text"].split()[-1])
                below = False if es >= first else None
            out.append({"recipe": r["recipe"], "horizon": r["horizon"], "bar": r["bar"], "edge_ann": e,
                        "edge_sharpe": es, "smallest_lead_80": r["smallest_lead_80"],
                        "smallest_lead_80_text": r["smallest_lead_80_text"], "below": below})
    return out


def edge_reach_note(reach, edges):
    if not reach:
        return "no lead sweep or no edge cell was run, so no edge is compared with the smallest lead seen"
    parts = []
    for e in edges:
        rs = [x for x in reach if x["edge_ann"] == e]
        if not rs:
            continue
        below = sum(x["below"] is True for x in rs)
        med = _median([x["edge_sharpe"] for x in rs])
        parts.append(f"{e * 100:g}% a year (median Sharpe lead {med:.2f}) is below the smallest lead with 80% power "
                     f"in {below} of {len(rs)} readings")
    return "; ".join(parts) + ". A reading is a recipe, horizon and bar; the edge's Sharpe is its return over the " \
        "challenger's yearly sd."

# ---- 30.4: autocorrelation, the AR(1) cell, the block bootstrap (A6) -------------------------------------

def band(n):
    """The 95% band of a white-noise sample autocorrelation: 1.96 / sqrt(n)."""
    return 1.96 / math.sqrt(n)


def acf(x, lags=LAGS):
    """Sample autocorrelations at lags 1 to `lags` (mean removed, both sums over the series, divided by the lag-0
    sum), a list of floats; zeros for a series with no spread."""
    x = np.asarray(x, dtype=float)
    xc = x - x.mean()
    c0 = float(xc @ xc)
    if c0 <= 0 or len(x) <= lags:
        return [0.0] * lags
    return [float(xc[:-k] @ xc[k:]) / c0 for k in range(1, lags + 1)]


def tuning_autocorrelations(params):
    """The lag 1 to 21 autocorrelations of SPY's and QQQ's daily returns in `params` (paired_paths.tuning_params'
    dict: the clamped tuning window), the 1.96 / sqrt(n) band and the lags outside it."""
    n = len(params["rs"])
    bd = band(n)
    out = {"n": n, "last_date": params["dates"][-1].isoformat(), "band": bd}
    for sym, key in (("spy", "rs"), ("qqq", "rq")):
        r = acf(params[key], LAGS)
        out[sym] = r
        out[f"{sym}_outside_band"] = [k + 1 for k, v in enumerate(r) if abs(v) > bd]
    return out


def return_autocorrelations(spy_path=pp.SPY_CSV, qqq_path=pp.QQQ_CSV):
    """The reader of A6: `tuning_autocorrelations` of the bar files through `engine.data.load_tuning_bars`, which
    clamps at 2024-12-02 and refuses the sealed file and data/forward/ (ADR-0039). SPY and QQQ returns only."""
    return tuning_autocorrelations(pp.tuning_params(spy_path, qqq_path))


def ar1_series(n, phi, rng):
    """`n` points of x_t = phi x_(t-1) + z_t, z standard normal, started from the stationary distribution."""
    x = rng.gauss(0.0, 1.0) / math.sqrt(1 - phi * phi)
    out = []
    for _ in range(n):
        out.append(x)
        x = phi * x + rng.gauss(0.0, 1.0)
    return out


def grw_ar1(params, n, rng, phi=AR_PHI):
    """The AR cell's asset returns (D137): the `grw` returns of SPY and QQQ filtered to AR(1) with coefficient `phi`
    about the window's mean, scaled so the marginal mean and volatility stay the walk's (the innovation is
    sqrt(1 - phi^2) times the walk's deviation); the cross-correlation at lag 0 is unchanged. phi 0 is `grw`."""
    a, b = pp.grw(params, n, rng)
    if not phi:
        return a, b
    mu = sum(params["rs"]) / len(params["rs"])
    k = math.sqrt(1 - phi * phi)

    def filt(r):
        out, x = [r[0]], r[0] - mu
        for v in r[1:]:
            x = phi * x + k * (v - mu)
            out.append(mu + x)
        return out
    return filt(a), filt(b)


def simulate_recipe(recipe, params, horizon, rng, rules, limits, costs, ar_phi=AR_PHI):
    """`paired_paths.simulate_path` for its two recipes, and the AR cell's path for `grw_ar1`."""
    if recipe != AR_RECIPE:
        return pp.simulate_path(recipe, params, horizon, rng, rules, limits, costs)
    n_hist = len(params["rs"])
    rs, rq = grw_ar1(params, n_hist + horizon, rng, ar_phi)
    return pp.candidate_returns(rules, pp.make_bars(rs, rq), n_hist, horizon, limits, costs)


def flat_top(t):
    """The flat-top lag window: 1 up to |t| = 1/2, 2 (1 - |t|) to |t| = 1, 0 beyond (Politis and White 2004, p. 58)."""
    t = abs(t)
    return 1.0 if t < 0.5 else (2.0 * (1.0 - t) if t <= 1.0 else 0.0)


def cb_length_from_autocov(R, M, n):
    """The (real) optimal circular block length of Politis and White (2004): G = sum_{|k| <= M} lam(k/M) |k| R(k),
    g(0) = sum_{|k| <= M} lam(k/M) R(k), D_CB = 4/3 g(0)^2 (eq. 13), b = (2 G^2 / D_CB)^(1/3) n^(1/3) (eq. 14).
    `R` the autocovariances from lag 0, at least to lag `M`."""
    G = 2.0 * sum(flat_top(k / M) * k * R[k] for k in range(1, M + 1))
    g0 = R[0] + 2.0 * sum(flat_top(k / M) * R[k] for k in range(1, M + 1))
    if g0 == 0.0:
        return math.inf if G else 0.0
    return (2.0 * G * G / (4.0 / 3.0 * g0 * g0)) ** (1.0 / 3.0) * n ** (1.0 / 3.0)


def block_length(x):
    """The circular block length for the series `x`: Politis and White (2004), m-hat the smallest positive lag whose
    next K_N = max(5, sqrt(log10 n)) autocorrelations all lie inside c sqrt(log10 n / n), c = 2 (p. 59; with none,
    the largest lag outside it), M = 2 m-hat, at most ceil(sqrt n) + K_N, rounded up and kept between 1 and n/3."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    cap = max(1, n // 3)
    if n < 8:
        return 1
    xc = x - x.mean()
    r0 = float(xc @ xc)
    if r0 <= 0:
        return 1
    kn = max(KN_MIN, math.ceil(math.sqrt(math.log10(n))))
    mmax = min(math.ceil(math.sqrt(n)) + kn, n - 1)
    R = [float(xc[:n - k] @ xc[k:]) / n for k in range(mmax + 1)]
    crit = PW_C * math.sqrt(math.log10(n) / n)
    rho = [v / R[0] for v in R]
    mhat = None
    for m in range(1, mmax - kn + 1):
        if all(abs(rho[m + k]) < crit for k in range(1, kn + 1)):
            mhat = m
            break
    if mhat is None:
        sig = [k for k in range(1, mmax + 1) if abs(rho[k]) >= crit]
        mhat = max(sig) if sig else 1
    b = cb_length_from_autocov(R, min(2 * mhat, mmax), n)
    return cap if not math.isfinite(b) else min(cap, max(1, math.ceil(b - 1e-9)))


def _np_rng(cell):
    """A numpy generator seeded from a hash of the cell's name (as the size check)."""
    return np.random.default_rng(int.from_bytes(hashlib.sha256(cell.encode()).digest()[:8], "big"))


def bootstrap_z(challenger, incumbent, rng, resamples=BOOT_RESAMPLES):
    """D138: the observed daily Sharpe difference (challenger less incumbent) over the sd of the same difference on
    `resamples` circular block resamples, the same blocks for both series. The block length is the larger of the two
    series' `block_length`. Returns (z, block length), or None when it cannot judge (under 8 returns, a series with
    no spread, no spread in the resampled differences)."""
    c, i = np.asarray(challenger, dtype=float), np.asarray(incumbent, dtype=float)
    n = len(c)
    if n < 8 or len(i) != n or not np.isfinite(c).all() or not np.isfinite(i).all() \
            or c.max() == c.min() or i.max() == i.min():
        return None
    b = max(block_length(c), block_length(i))
    nb = -(-n // b)
    idx = ((rng.integers(0, n, size=(resamples, nb))[:, :, None] + np.arange(b)) % n).reshape(resamples, -1)[:, :n]
    xc, xi = c[idx], i[idx]
    with np.errstate(all="ignore"):
        d = xc.mean(axis=1) / xc.std(axis=1, ddof=1) - xi.mean(axis=1) / xi.std(axis=1, ddof=1)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return None
    se = float(d.std(ddof=1))
    if se <= SD_FLOOR:
        return None
    obs = c.mean() / c.std(ddof=1) - i.mean() / i.std(ddof=1)
    return float(obs / se), int(b)


def boot_looks(horizon):
    """The bootstrap check's looks, as sessions: 60, 80, 100 and so on every 20 sessions, and `horizon`."""
    out = list(range(MIN_SESSIONS, horizon + 1, BOOT_EVERY))
    return out if out[-1] == horizon else out + [horizon]


@lru_cache(maxsize=None)
def _boot_bounds(m, horizon):
    """{returns at the look: z boundary} at level 0.05 / m over `boot_looks(horizon)` (a look at session k reads
    k - 1 returns)."""
    looks = [k - 1 for k in boot_looks(horizon)]
    return dict(zip(looks, spending_bounds(ALPHA / m, looks)))


class BootBars:
    """The bootstrap's z for one path's returns, cached by look and pair, so the uncorrected and the corrected
    bars read the very same resamples. Seeded from the cell's name, the look and the pair."""

    def __init__(self, rets, cell, seed, resamples=BOOT_RESAMPLES):
        self.rets, self.cell, self.seed, self.resamples = rets, cell, seed, resamples
        self._z = {}

    def z(self, n, i, inc):
        key = (n, i, inc)
        if key not in self._z:
            rng = _np_rng(f"{self.seed}/boot/{self.cell}/{n}/{i}/{inc}")
            self._z[key] = bootstrap_z(self.rets[i][:n], self.rets[inc][:n], rng, self.resamples)
        return self._z[key]

    def bar(self, bound_at, lengths):
        """(n, i, inc) -> z when it is at or above `bound_at(n)`, else None; the block length of each look read is
        appended to `lengths`."""
        def f(n, i, inc):
            r = self.z(n, i, inc)
            if r is None:
                return None
            lengths.append(r[1])
            return r[0] if r[0] >= bound_at(n) else None
        return f


def _spread(rows):
    """{median, min, max} per lag over the rows (lists of equal length)."""
    a = np.array(rows)
    return {"median": [float(v) for v in np.median(a, axis=0)], "min": [float(v) for v in a.min(axis=0)],
            "max": [float(v) for v in a.max(axis=0)]}


def run_measure(*, spy_path=pp.SPY_CSV, qqq_path=pp.QQQ_CSV, candidates_path=pp.CANDIDATES, incumbent_path=INCUMBENT,
                limits_path=LIMITS, costs_path=COSTS, seed=SEED, paths=PATHS, paths_noedge=PATHS_NOEDGE,
                horizons=HORIZONS, edges=EDGES, recipes=pp.RECIPES, ms=MS, size_walks=SIZE_WALKS,
                leads=LEAD_SWEEP, worse=WORSE_LEAD, ar_phi=AR_PHI, acf_paths=ACF_PATHS, boot_paths=BOOT_PATHS,
                boot_resamples=BOOT_RESAMPLES, out_path=None):
    """Run the measurement; write the JSON to `out_path` (sorted keys, no timestamp: the same seed gives the same
    bytes) and return it. `paths_noedge` paths a no-edge cell, the first `paths` of them also run with each edge,
    each lead of the sweep `leads`, and (when `worse` is above 0) the worse rule at `worse` below its Sharpe and a
    clone (no edge, the same chosen challenger) on those paths. K, the challengers in the cell, is always among
    the `ms`. `size_walks` Gaussian walks a (horizon, m) check the boundary's size (0 skips it).
    Plan/30, chunk 30.4: `ar_phi` above 0 adds the AR(1) no-edge cell `grw_ar1` (D137; outside the default's check);
    `acf_paths` above 0 reads the autocorrelations of the tuning window and of the rule differences on that many
    block-shuffled and AR-cell paths; `boot_paths` above 0 runs the bootstrap check (D138) on that many paths of each
    no-edge cell, `boot_resamples` resamples at each look. Each is skipped at 0."""
    if not horizons or min(horizons) < MIN_SESSIONS:
        raise ValueError(f"every horizon must be at least {MIN_SESSIONS} sessions")
    params = pp.tuning_params(spy_path, qqq_path)           # the only way a bar enters: the clamped loader
    limits, costs = load_limits(limits_path), load_costs(costs_path)
    rules = pp.load_candidates(candidates_path)
    inc = incumbent_index(rules, incumbent_path)
    K = len(rules) - 1
    ms = tuple(sorted(set(ms) | {K}))
    leads = tuple(sorted(leads))
    hmax, names = max(horizons), bar_names(ms)
    tallies, rho_b, edge_sh = {}, {}, {}
    all_recipes = tuple(recipes) + ((AR_RECIPE,) if ar_phi else ())
    acf_rows, boot_tallies, boot_blocks = {}, {}, {}
    boot_names = ("bootstrap", "bootstrap_corr", f"paired_m{K}_looks", f"paired_m{K}_looks_corr")
    z_unc = ND.inv_cdf(1 - ALPHA / K)
    for recipe in all_recipes:
        for p in range(paths_noedge):
            rets = simulate_recipe(recipe, params, hmax, random.Random(f"{seed}/{recipe}/{p}"), rules, limits, costs, ar_phi)
            edge_idx = random.Random(f"{seed}/{recipe}/{p}/edge").choice([i for i in range(len(rules)) if i != inc])
            variants = [("noedge", 0.0, rets)]
            if p < paths and recipe != AR_RECIPE:
                sd_ann = overfit.sd(rets[edge_idx]) * math.sqrt(TRADING_DAYS)
                variants += [("edge", e, inject_edge(rets, edge_idx, e)) for e in edges]
                variants += [("lead", l, inject_lead(rets, edge_idx, l)) for l in leads]
                if worse:
                    variants += [("worse", -worse, inject_lead(rets, edge_idx, -worse)), ("clone", 0.0, rets)]
                for e in edges:
                    edge_sh.setdefault((recipe, e), []).append(e / sd_ann if sd_ann > 0 else 0.0)
                for h in horizons:
                    rho_b.setdefault((recipe, h), []).append(
                        (_corr(rets[edge_idx][:h], rets[inc][:h]), overfit.mean(rets[inc][:h]) / overfit.sd(rets[inc][:h])))
            if p < min(acf_paths, paths_noedge) and recipe in (AR_RECIPE, "block_shuffle"):
                rows = acf_rows.setdefault(recipe, [])
                rows.extend(acf([a - b for a, b in zip(rets[i], rets[inc])], LAGS) for i in range(len(rules)) if i != inc)
            for kind, value, vr in variants:
                bars = PathBars(vr)
                if kind == "noedge" and p < boot_paths:
                    boot = BootBars(vr, f"{recipe}/{p}", seed, boot_resamples)
                    for h in horizons:
                        looks, lengths, bnd = boot_looks(h), [], _boot_bounds(K, h)
                        runs = {"bootstrap": boot.bar(lambda n: z_unc, lengths),
                                "bootstrap_corr": boot.bar(lambda n, b=bnd: b[n], lengths),
                                boot_names[2]: bars.bar(f"paired_m{K}"),
                                boot_names[3]: lambda n, i, inc, b=bnd: bars.paired(n, i, inc, K, 0.0, b[n])}
                        for nm in boot_names:
                            boot_tallies.setdefault((recipe, h, nm), Tally()).add(
                                run_peeks(len(rules), inc, h, runs[nm], sessions=looks), None)
                        boot_blocks.setdefault((recipe, h), []).extend(lengths)
                for name in names:
                    corrected = parse_bar(name)[2]
                    full = None if corrected else run_peeks(len(rules), inc, hmax, bars.bar(name))
                    for h in horizons:
                        # a boundary is the horizon's own, so a corrected bar is run once per horizon; the others
                        # read a horizon off the longest run (the run is causal)
                        ch = run_peeks(len(rules), inc, h, bars.bar(name, h)) if corrected else \
                            [c for c in full if c[0] <= h]
                        t = tallies.setdefault((recipe, h, kind, value, name), Tally())
                        t.add(ch, edge_idx)
    cells = []
    for recipe in all_recipes:
        for h in horizons:
            for kind, vals in (("noedge", (0.0,)), ("edge", tuple(edges)), ("lead", leads),
                               ("worse", (-worse,) if worse else ()), ("clone", (0.0,) if worse else ())):
                for v in vals:
                    if (recipe, h, kind, v, names[0]) not in tallies:
                        continue
                    n = tallies[(recipe, h, kind, v, names[0])].paths
                    cells.append({"recipe": recipe, "horizon": h, "kind": kind, "paths": n,
                                  "edge_ann": v if kind in ("noedge", "edge") else None,
                                  "sharpe_lead": v if kind in ("lead", "worse") else None,
                                  "bars": [{"bar": nm, **tallies[(recipe, h, kind, v, nm)].report(h, CHOSEN_KEY[kind])}
                                           for nm in names]})
    size = [r for h in horizons for r in boundary_size(h, ms, walks=size_walks, seed=seed)] if size_walks else []
    cell_keys = [(r, h) for r in recipes for h in horizons]
    rates = {MEMMEL: {}, SCALED: {}}
    for c in cells:
        if c["kind"] == "noedge" and c["recipe"] in recipes:
            by = {x["bar"]: x["any_change"]["rate"] for x in c["bars"]}
            rates[MEMMEL][(c["recipe"], c["horizon"])] = by[f"paired_m{K}_corr"]
            rates[SCALED][(c["recipe"], c["horizon"])] = by[f"scaled_m{K}_corr"]
    todays = {(c["recipe"], c["horizon"]): x["any_change"]["rate"] for c in cells if c["kind"] == "noedge" and c["recipe"] in recipes
              for x in c["bars"] if x["bar"] == "today"}
    picked = pick_default(rates, todays=todays, cells=cell_keys)
    floors = {}
    for (recipe, h), rb in rho_b.items():
        rho, b = _median([x[0] for x in rb]), _median([x[1] for x in rb])
        for m in ms:
            f = one_look_floor(h, rho, m, b)
            floors[(recipe, h, m)] = {"n": h, "rho": rho, "incumbent_daily_sharpe": b, "m": m, "floor_ann": f}
    rows = sweep_rows(tallies, recipes, horizons, names, leads, floors, ms) if leads else []
    wr = []
    if worse:
        for recipe in recipes:
            for h in horizons:
                for nm in names:
                    w = tallies.get((recipe, h, "worse", -worse, nm))
                    c = tallies.get((recipe, h, "clone", 0.0, nm))
                    if w is None or c is None:
                        continue
                    wrate = w.report(h, "worse_adopted")["worse_adopted"]["rate"]
                    crate = c.report(h, "chosen_adopted")["chosen_adopted"]["rate"]
                    wr.append({"recipe": recipe, "horizon": h, "bar": nm, "worse_rate": wrate, "clone_rate": crate,
                               "ratio": wrate / crate if crate else None})
    sh = {k: _median(v) for k, v in edge_sh.items()}
    reach = edge_reach(rows, sh, recipes, horizons, edges) if rows else []
    autocorr = None
    if acf_paths:
        autocorr = {"lags": LAGS, "tuning": tuning_autocorrelations(params),
                    "differences": [{"recipe": r, "paths": min(acf_paths, paths_noedge), "series": len(rows),
                                     "n_returns": hmax - 1, **_spread(rows)}
                                    for r, rows in sorted(acf_rows.items())],
                    "note": "challenger-minus-incumbent daily returns, every challenger of each path; median and "
                            "range per lag over those series; the band is 1.96 / sqrt(n_returns)"}
    boot_check = None
    if boot_paths:
        cells_b = []
        for recipe in all_recipes:
            for h in horizons:
                if (recipe, h, boot_names[0]) not in boot_tallies:
                    continue
                bl = boot_blocks.get((recipe, h)) or []
                cells_b.append({"recipe": recipe, "horizon": h, "paths": boot_tallies[(recipe, h, boot_names[0])].paths,
                                "looks": boot_looks(h),
                                "bars": [{"bar": nm, **boot_tallies[(recipe, h, nm)].report(h)} for nm in boot_names],
                                "block_length": {"n": len(bl), "min": min(bl) if bl else None,
                                                 "median": statistics.median(bl) if bl else None,
                                                 "max": max(bl) if bl else None}})
        boot_check = {"m": K, "d": 0.0, "paths": min(boot_paths, paths_noedge), "resamples": boot_resamples,
                      "looks_rule": "sessions 60, 80, 100 and so on every 20, and H", "cells": cells_b,
                      "block_rule": "the larger of the two series' Politis-White (2004) circular block lengths, "
                                    "rounded up, between 1 and n / 3",
                      "bars": "bootstrap, bootstrap_corr: the bootstrap z against z_{1 - 0.05 / K} and against the "
                              "boundary of these looks; paired_mK_looks, paired_mK_looks_corr: Memmel's test (d = 0) "
                              "on the same paths and looks"}
    doc = {"seed": seed, "paths": paths, "paths_noedge": paths_noedge, "horizons": list(horizons),
           "edges": list(edges), "leads": list(leads), "worse_lead": worse, "recipes": list(recipes),
           "ms": list(ms), "K": K, "ds": list(LEADS), "n_trials": N_TRIALS,
           "candidates": [paper_rules.label(r) for r in rules], "incumbent": inc,
           "tuning_returns": len(params["rs"]), "tuning_last_date": params["dates"][-1].isoformat(),
           "path_seeds": "random.Random(f'{seed}/{recipe}/{path}'), edge pick '/edge'",
           "size_walks": size_walks, "size_check": size,
           "default": {"read_at_m": K, "d": 0.0, "limit": MAX_NOEDGE_RATE, "picked": picked,
                       "rule": "first of memmel, scaled_difference with a no-edge any-change rate at most the limit "
                               "in every recipe and horizon (corrected, m = K, d = 0, point estimate), else none",
                       "rates": {nm: {f"{r}/{h}": v for (r, h), v in sorted(rt.items())} for nm, rt in rates.items()}},
           "ar_phi": ar_phi, "acf_paths": acf_paths, "autocorrelation": autocorr, "bootstrap_check": boot_check,
           "sweep": rows, "worse_rule": wr, "edge_reach": reach, "edge_reach_note": edge_reach_note(reach, edges),
           "cells": cells}
    if out_path is not None:
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(doc, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    return doc


def _csv(cast):
    return lambda s: tuple(cast(x) for x in s.split(",") if x)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--paths", type=int, default=PATHS, help="paths a known-edge cell")
    ap.add_argument("--paths-noedge", type=int, default=PATHS_NOEDGE, help="paths a no-edge cell")
    ap.add_argument("--horizons", type=_csv(int), default=HORIZONS)
    ap.add_argument("--edges", type=_csv(float), default=EDGES)
    ap.add_argument("--recipes", type=_csv(str), default=pp.RECIPES)
    ap.add_argument("--size-walks", type=int, default=SIZE_WALKS, help="Gaussian walks a (horizon, m) in the size check")
    ap.add_argument("--leads", type=_csv(float), default=LEAD_SWEEP, help="yearly Sharpe leads of the sweep")
    ap.add_argument("--worse", type=float, default=WORSE_LEAD, help="the worse rule's Sharpe deficit (0 skips)")
    ap.add_argument("--ar-phi", type=float, default=AR_PHI, help="the AR(1) cell's coefficient (0 skips the cell)")
    ap.add_argument("--acf-paths", type=int, default=ACF_PATHS, help="paths whose rule differences' autocorrelations are read (0 skips)")
    ap.add_argument("--boot-paths", type=int, default=BOOT_PATHS, help="paths a no-edge cell of the bootstrap check (0 skips)")
    ap.add_argument("--boot-resamples", type=int, default=BOOT_RESAMPLES)
    ap.add_argument("--out", type=Path, default=None, help="default results/paired-measure-seed<seed>.json")
    a = ap.parse_args(argv)
    out = a.out or ROOT / "results" / f"paired-measure-seed{a.seed}.json"
    try:
        doc = run_measure(seed=a.seed, paths=a.paths, paths_noedge=a.paths_noedge, horizons=a.horizons,
                          edges=a.edges, recipes=a.recipes, size_walks=a.size_walks, leads=a.leads, worse=a.worse, ar_phi=a.ar_phi,
                          acf_paths=a.acf_paths, boot_paths=a.boot_paths, boot_resamples=a.boot_resamples, out_path=out)
    except (DataError, ValueError) as e:
        print(f"paired_measure: {e}", file=sys.stderr)
        return 2
    print(f"wrote {out}: {len(doc['cells'])} cells, seed {a.seed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
