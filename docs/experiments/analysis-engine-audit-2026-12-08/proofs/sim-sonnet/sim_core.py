"""Core: synthetic return generators and a vectorised re-implementation of scripts/loop_decision.evidence
for the FIRST change (dwell and change-budget limbs are then trivially met). Equivalence with the real
function is checked in validate_real.py."""
import math
from statistics import NormalDist
import numpy as np

ND = NormalDist()
EULER = 0.5772156649015329
Z95 = ND.inv_cdf(0.95)
SIGMA_ANN = 0.15
SIGMA_D = SIGMA_ANN / math.sqrt(252)
SEED = 20261208


def emax_const(n):          # engine.overfit.expected_max_sharpe(var,n) = sqrt(var)*const
    return (1 - EULER) * ND.inv_cdf(1 - 1 / n) + EULER * ND.inv_cdf(1 - 1 / (n * math.e))


def gen(rng, P, T, srs, rho, kind="gauss", df=4.0, phi=0.1, alpha=0.10, beta=0.85):
    """Daily returns (P,T,M); series 0 = incumbent, 1.. = candidates. Equicorrelated (rho) innovations,
    annual vol 15%, true annual Sharpe srs[i] (mean = SR*sigma_ann/252)."""
    M = len(srs)
    mu = np.array(srs, float) * SIGMA_ANN / 252.0
    f = rng.standard_normal((P, T, 1))
    e = rng.standard_normal((P, T, M))
    z = math.sqrt(rho) * f + math.sqrt(1 - rho) * e
    if kind == "gauss":
        x = z
    elif kind == "t":
        w = rng.chisquare(df, (P, T, 1)) / df
        x = z / np.sqrt(w) * math.sqrt((df - 2) / df)          # shared mixing: multivariate t, unit variance
    elif kind == "garch":
        h = np.ones((P, M)); x = np.empty_like(z); om = 1 - alpha - beta
        for t in range(T):
            x[:, t, :] = np.sqrt(h) * z[:, t, :]
            h = om + alpha * x[:, t, :] ** 2 + beta * h
    elif kind == "ar1":
        x = np.empty_like(z); x[:, 0, :] = z[:, 0, :]; s = math.sqrt(1 - phi * phi)
        for t in range(1, T):
            x[:, t, :] = phi * x[:, t - 1, :] + s * z[:, t, :]
    else:
        raise ValueError(kind)
    # fat tails can give a daily return below -100% (unphysical, log1p undefined): floor at -90% (affects ~1e-6 of days)
    return np.maximum(mu + SIGMA_D * x, -0.9)


def per_candidate_pass(R, n_trials, min_sessions=60):
    """R (P,T,M). Returns bool (P,T,K): candidate k (series k+1) passes dsr>=0.95 at n_trials AND beats the
    shadow (= incumbent series 0, never changed) AND has >= min_sessions curve points (T_returns+1)."""
    P, T, M = R.shape
    Tn = np.arange(1, T + 1, dtype=float)[None, :, None]
    S1 = np.cumsum(R, 1); S2 = np.cumsum(R ** 2, 1); S3 = np.cumsum(R ** 3, 1); S4 = np.cumsum(R ** 4, 1)
    mean = S1 / Tn
    m2 = S2 / Tn - mean ** 2
    m3 = S3 / Tn - 3 * mean * S2 / Tn + 2 * mean ** 3
    m4 = S4 / Tn - 4 * mean * S3 / Tn + 6 * mean ** 2 * S2 / Tn - 3 * mean ** 4
    with np.errstate(all="ignore"):
        svar = (S2 - S1 ** 2 / Tn) / np.maximum(Tn - 1, 1)
        sr = mean / np.sqrt(svar)
        skew = m3 / m2 ** 1.5
        kurt = m4 / m2 ** 2
        var_sr = np.var(sr, axis=2, ddof=1, keepdims=True)                       # (P,T,1) Sharpe variance of all rules
        srstar = np.sqrt(var_sr) * emax_const(n_trials)
        den = 1 - skew * sr + (kurt - 1) / 4 * sr * sr
        z = (sr - srstar) * np.sqrt(np.maximum(Tn - 1, 0)) / np.sqrt(den)
        ok = (den > 0) & (z >= Z95) & (Tn >= 3)
    cum = np.cumsum(np.log1p(R), 1)
    beats = cum[:, :, 1:] > cum[:, :, :1]
    sess = (Tn + 1 >= min_sessions)
    return ok[:, :, 1:] & beats & sess


def first_pass_days(R, n_trials_list, leader=False):
    """For each n_trials: (P,) first session (curve points) at which the loop would make its first change,
    under policy 'any' (some candidate passes) and 'leader' (the candidate with the highest cumulative return
    is the one proposed). inf when never within the horizon."""
    out = {}
    cum = np.cumsum(np.log1p(R), 1)[:, :, 1:]
    lead = np.argmax(cum, axis=2)
    for nt in n_trials_list:
        ok = per_candidate_pass(R, nt)
        anyp = ok.any(2)
        res = {"any": _first(anyp)}
        if leader:
            res["leader"] = _first(np.take_along_axis(ok, lead[:, :, None], 2)[:, :, 0])
        out[nt] = res
    return out


def _first(b):
    idx = np.argmax(b, axis=1).astype(float) + 2        # return index i (0-based) -> sessions = i+2 points
    idx[~b.any(1)] = np.inf
    return idx


def run_cell(cell_id, P, T, srs, rho, n_trials_list, kind="gauss", chunk=250, leader=False, **kw):
    """Monte Carlo: P paths in chunks. Seed: default_rng([SEED, cell_id, chunk_no])."""
    acc = {nt: {"any": [], "leader": []} for nt in n_trials_list}
    for c in range(math.ceil(P / chunk)):
        p = min(chunk, P - c * chunk)
        rng = np.random.default_rng([SEED, cell_id, c])
        R = gen(rng, p, T, srs, rho, kind, **kw)
        fp = first_pass_days(R, n_trials_list, leader)
        for nt in n_trials_list:
            for k, v in fp[nt].items():
                acc[nt][k].append(v)
    return {nt: {k: np.concatenate(v) for k, v in d.items() if v} for nt, d in acc.items()}


def cdf_at(fp, horizons):
    return {h: float(np.mean(fp <= h)) for h in horizons}


def quantile_day(fp, q):
    s = np.sort(fp)
    i = int(math.ceil(q * len(s))) - 1
    return None if not np.isfinite(s[i]) else int(s[i])
