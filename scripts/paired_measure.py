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

Bars, all through the same change loop (limbs 1 to 3 applied to every one, limbs 5 and 6 not simulated, so a
false-pass rate here is an upper bound on the full bar's):
  today        limb 4 alone: overfit.dsr_of of the challenger at N = 168 over the eight candidates' returns, bar 0.95
  paired_mM    engine.paired.paired_test, uncorrected for the daily looks, Bonferroni at m = M (1, 39, 168)
  scaled_mM    the challenger scaled to the incumbent's sd, a paired t on the daily difference (D133), at m = M
Where several challengers pass on a session the best score takes it (DSR for today, the statistic for the others;
a tie goes to the lowest candidate index). The test uses the whole forward window since its start, after a change
too (a gap in the spec, logged in plan/pending/21.3.md).

Bars come only from `engine.data.load_tuning_bars` (via paired_paths.tuning_params), which clamps at 2024-12-02 and
refuses the sealed file and data/forward/ (ADR-0039): no bar after the cut reaches a generator. Seeded with strings
(`random.Random(f"{seed}/...")`), so a path does not depend on how many others ran. Standard library plus the engine.
"""
import argparse
import json
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import paired_paths as pp  # noqa: E402

from engine import loop_log, overfit, paper_rules  # noqa: E402
from engine.broker import load_costs  # noqa: E402
from engine.data import DataError  # noqa: E402
from engine.governor import load_limits  # noqa: E402
from engine.paired import paired_test  # noqa: E402

SEED = 20261208
PATHS, PATHS_NOEDGE = 1000, 4000
HORIZONS = (60, 126, 252)
EDGES = (0.02, 0.05, 0.10)
MS = (1, 39, 168)
N_TRIALS = 168                 # the registry's lines: the N today's limb 4 uses
DSR_BAR = 0.95                 # ADR-0036 limb 4
ALPHA = 0.05
MIN_SESSIONS, MIN_DWELL = 60, 20     # ADR-0036 limbs 1 and 2 (limb 3: one change in 20 sessions is the same gap)
TRADING_DAYS = 252
Z95 = 1.959963984540054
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

    def paired(self, n, i, inc, m):
        key = (n, i, inc)
        if key not in self._pt:
            self._pt[key] = paired_test(self.rets[i][:n], self.rets[inc][:n], m=1)
        r = self._pt[key]
        return r["statistic"] if r is not None and r["p_value"] < ALPHA / m else None

    def scaled(self, n, i, inc, m):
        key = (n, i, inc)
        if key not in self._st:
            self._st[key] = scaled_difference(self.rets[i][:n], self.rets[inc][:n], m=1)
        r = self._st[key]
        return r["statistic"] if r is not None and r["p_value"] < ALPHA / m else None

    def bar(self, name):
        """The bar function (n, i, inc) -> score or None for a bar name."""
        if name == "today":
            return self.todays
        kind, m = name.split("_m")
        fn = self.paired if kind == "paired" else self.scaled
        return lambda n, i, inc, _m=int(m): fn(n, i, inc, _m)


def run_peeks(n_cands, inc0, horizon, bar_fn):
    """The loop's daily peeks with the change budget: on every session k from 60 to `horizon` (a look at the
    first k - 1 returns), unless the rule in force has been in place under 20 sessions, each challenger is scored
    by `bar_fn(n, i, incumbent)` and the best passer replaces the incumbent. Returns [(k, new incumbent), ...]."""
    inc, last, out = inc0, None, []
    for k in range(MIN_SESSIONS, horizon + 1):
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


def bar_names(ms=MS):
    return ["today"] + [f"{k}_m{m}" for k in ("paired", "scaled") for m in ms]


class Tally:
    def __init__(self):
        self.paths = self.any = self.edge_any = self.edge_first = self.changes = 0
        self.first = []

    def add(self, changes, edge_idx):
        self.paths += 1
        if changes:
            self.any += 1
            self.first.append(changes[0][0])
            self.edge_first += edge_idx is not None and changes[0][1] == edge_idx
            self.edge_any += edge_idx is not None and any(i == edge_idx for _, i in changes)
        self.changes += len(changes)

    def report(self, horizon, edge):
        def rate(k):
            lo, hi = wilson(k, self.paths)
            return {"k": k, "n": self.paths, "rate": k / self.paths if self.paths else None, "wilson95": [lo, hi]}
        out = {"any_change": rate(self.any),
               "median_first_pass": statistics.median(self.first) if self.first else None,
               "changes_per_year": self.changes / self.paths * TRADING_DAYS / horizon if self.paths else None}
        if edge:
            out["power"] = rate(self.edge_any)             # the edge challenger was adopted at some change
            out["power_first"] = rate(self.edge_first)     # the first change on the path went to it
        return out


def incumbent_index(rules, incumbent_path):
    key = loop_log.rule_key(paper_rules.read(incumbent_path))
    for i, r in enumerate(rules):
        if loop_log.rule_key(r) == key:
            return i
    raise ValueError(f"the incumbent in {incumbent_path} is not among the candidates")


def run_measure(*, spy_path=pp.SPY_CSV, qqq_path=pp.QQQ_CSV, candidates_path=pp.CANDIDATES, incumbent_path=INCUMBENT,
                limits_path=LIMITS, costs_path=COSTS, seed=SEED, paths=PATHS, paths_noedge=PATHS_NOEDGE,
                horizons=HORIZONS, edges=EDGES, recipes=pp.RECIPES, ms=MS, out_path=None):
    """Run the measurement; write the JSON to `out_path` (sorted keys, no timestamp: the same seed gives the same
    bytes) and return it. `paths_noedge` paths a no-edge cell, the first `paths` of them also run with each edge."""
    if not horizons or min(horizons) < MIN_SESSIONS:
        raise ValueError(f"every horizon must be at least {MIN_SESSIONS} sessions")
    params = pp.tuning_params(spy_path, qqq_path)           # the only way a bar enters: the clamped loader
    limits, costs = load_limits(limits_path), load_costs(costs_path)
    rules = pp.load_candidates(candidates_path)
    inc = incumbent_index(rules, incumbent_path)
    hmax, names = max(horizons), bar_names(ms)
    tallies = {}
    for recipe in recipes:
        for p in range(paths_noedge):
            rets = pp.simulate_path(recipe, params, hmax, random.Random(f"{seed}/{recipe}/{p}"), rules, limits, costs)
            edge_idx = random.Random(f"{seed}/{recipe}/{p}/edge").choice([i for i in range(len(rules)) if i != inc])
            for edge in (0.0,) + (tuple(edges) if p < paths else ()):
                bars = PathBars(inject_edge(rets, edge_idx, edge))
                for name in names:
                    full = run_peeks(len(rules), inc, hmax, bars.bar(name))
                    for h in horizons:
                        t = tallies.setdefault((recipe, h, edge, name), Tally())
                        t.add([c for c in full if c[0] <= h], edge_idx if edge else None)
    cells = []
    for recipe in recipes:
        for h in horizons:
            for edge in (0.0,) + tuple(edges):
                if (recipe, h, edge, names[0]) not in tallies:
                    continue
                n = tallies[(recipe, h, edge, names[0])].paths
                cells.append({"recipe": recipe, "horizon": h, "edge_ann": edge, "paths": n,
                              "bars": [{"bar": nm, **tallies[(recipe, h, edge, nm)].report(h, edge)} for nm in names]})
    doc = {"seed": seed, "paths": paths, "paths_noedge": paths_noedge, "horizons": list(horizons),
           "edges": list(edges), "recipes": list(recipes), "ms": list(ms), "n_trials": N_TRIALS,
           "candidates": [paper_rules.label(r) for r in rules], "incumbent": inc,
           "tuning_returns": len(params["rs"]), "tuning_last_date": params["dates"][-1].isoformat(),
           "path_seeds": "random.Random(f'{seed}/{recipe}/{path}'), edge pick '/edge'", "cells": cells}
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
    ap.add_argument("--out", type=Path, default=None, help="default results/paired-measure-seed<seed>.json")
    a = ap.parse_args(argv)
    out = a.out or ROOT / "results" / f"paired-measure-seed{a.seed}.json"
    try:
        doc = run_measure(seed=a.seed, paths=a.paths, paths_noedge=a.paths_noedge, horizons=a.horizons,
                          edges=a.edges, recipes=a.recipes, out_path=out)
    except (DataError, ValueError) as e:
        print(f"paired_measure: {e}", file=sys.stderr)
        return 2
    print(f"wrote {out}: {len(doc['cells'])} cells, seed {a.seed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
