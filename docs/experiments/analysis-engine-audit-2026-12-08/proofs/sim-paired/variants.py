"""Variants of limb 4 of the ADR-0036 evidence bar, vectorised. Synthetic returns only.

Imports the SIM harness from the repo's proofs folder by path (not copied):
docs/experiments/analysis-engine-audit-2026-12-08/proofs/sim-opus/common.py (gen_equity, fast_pass, first_day).

Variants (each returns a (P, K, T) pass matrix on the first-change path, as common.fast_pass does):
  V0     the bar as coded (common.fast_pass itself)
  V1     limb 4 replaced by spec 21's paired test: Sharpe difference, Memmel (2003) paired SE, one-sided,
         level 0.05/m (Bonferroni); limbs 1, 2, 3, 5 unchanged; limb 6 (fragile) is False as in the harness
  V1no5  as V1 without limb 5 (spec 21's own measurement applies limbs 1-3 only)
  V1s    as V1 with spec 21's second candidate: return difference scaled to equal volatility, paired t-test
  V3a    S3-A option (a): spread = max(spread of the counted trials' Sharpes, 1/(T-1))
  V3b    S3-A option (b): as (a) at the effective N
  V3c    S3-A option (c): spread from the forward rules without the challenger; refuse below Q_UNLIKE unlike rules
  V4     V1 tested only at sessions 60, 120, 250, 500 with an O'Brien-Fleming-type alpha-spending boundary
         (NOT IN ANY SPEC; an illustration)
"""
import math
import os
import sys
from statistics import NormalDist

import numpy as np

HARNESS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sim-opus")  # proofs/sim-opus
sys.path.insert(0, HARNESS)
import common as C  # noqa: E402  (the SIM harness, imported by path)

ND = NormalDist()
ALPHA = 0.05
Q_UNLIKE = 3          # option (c): "fewer than a stated number of unlike rules" -- number not stated; 3 picked
UNLIKE_CUT = 0.7      # "unlike" = a different cluster at engine/trials.py EFFECTIVE_CUT (average linkage)
LOOKS = (60, 120, 250, 500)   # V4 only


# ---------- small numeric helpers ----------
def zcrit(alpha):
    return ND.inv_cdf(1 - alpha)


def t_crit(alpha, df):
    """Upper-alpha quantile of Student t (Abramowitz & Stegun 26.7.5, 4 terms); df array."""
    x = zcrit(alpha)
    v = np.asarray(df, float)
    g1 = (x ** 3 + x) / 4
    g2 = (5 * x ** 5 + 16 * x ** 3 + 3 * x) / 96
    g3 = (3 * x ** 7 + 19 * x ** 5 + 17 * x ** 3 - 15 * x) / 384
    g4 = (79 * x ** 9 + 776 * x ** 7 + 1482 * x ** 5 - 1920 * x ** 3 - 945 * x) / 92160
    with np.errstate(divide="ignore"):
        return x + g1 / v + g2 / v ** 2 + g3 / v ** 3 + g4 / v ** 4


def emax_coef(N):
    N = np.asarray(N, float)
    out = np.full(N.shape, np.nan)
    ok = N >= 2
    g = 0.5772156649015329
    f = np.vectorize(lambda n: (1 - g) * ND.inv_cdf(1 - 1 / n) + g * ND.inv_cdf(1 - 1 / (n * math.e)))
    if ok.any():
        out[ok] = f(N[ok])
    return out


def obf_bounds(alpha, looks=LOOKS, grid=0.004):
    """One-sided group-sequential boundaries (z scale) for the Lan-DeMets O'Brien-Fleming-type spending
    function a(t) = 2 - 2 Phi(z_{1-a/2} / sqrt t), information = returns seen (session - 1).
    Exact recursive numerical integration on a grid (Armitage-McPherson-Rowe)."""
    n = np.array([s - 1 for s in looks], float)
    t = n / n[-1]
    za = ND.inv_cdf(1 - alpha / 2)
    spend = np.array([2 - 2 * ND.cdf(za / math.sqrt(x)) for x in t])
    s = np.arange(-9.0, 12.0, grid)                       # B(t) grid, Var B(t) = t
    phi = lambda x, v: np.exp(-x * x / (2 * v)) / math.sqrt(2 * math.pi * v)
    bounds, f, prev_t, spent = [], None, 0.0, 0.0
    for k, tk in enumerate(t):
        dv = tk - prev_t
        f = phi(s, tk) if f is None else (phi(s[:, None] - s[None, :], dv) @ f) * grid
        target = spend[k] - spent
        if target <= 1e-300:
            c = 40.0
        else:
            lo, hi = -2.0, 40.0
            for _ in range(80):
                mid = (lo + hi) / 2
                p = f[s > mid * math.sqrt(tk)].sum() * grid if mid * math.sqrt(tk) < s[-1] else 0.0
                if p > target:
                    lo = mid
                else:
                    hi = mid
            c = hi
            if c * math.sqrt(tk) > s[-1] - 1:                 # beyond the grid: the plain normal tail
                c = ND.inv_cdf(1 - target)
        bounds.append(c)
        f = np.where(s > c * math.sqrt(tk), 0.0, f)
        spent = spend[k]
        prev_t = tk
    return {"looks": list(looks), "info": [round(x, 4) for x in t], "spend": [float(x) for x in spend],
            "z_bounds": [round(float(b), 4) for b in bounds]}


# ---------- moments shared by every variant ----------
def moments(eq):
    """Per path, series, day: per-period Sharpe, skew, kurt, sd, correlation with series 0 (rule in force),
    cumulative return; index i of the last axis = i+1 returns (curve point t = i+2), as in common.fast_pass."""
    P, M, T = eq.shape
    R = eq[:, :, 1:] / eq[:, :, :-1] - 1
    c = R[:, :, :1]
    X = R - c
    n = np.arange(1, T, dtype=float)
    S1 = np.cumsum(X, 2); S2 = np.cumsum(X * X, 2); S3 = np.cumsum(X ** 3, 2); S4 = np.cumsum(X ** 4, 2)
    SX0 = np.cumsum(X * X[:, :1], 2)
    with np.errstate(divide="ignore", invalid="ignore"):
        mx = S1 / n
        var_s = (S2 - S1 * mx) / (n - 1)
        sd = np.sqrt(np.maximum(var_s, 0))
        mean = mx + c
        SR = np.where(sd > 0, mean / sd, 0.0)
        m2 = S2 / n - mx ** 2
        m3 = S3 / n - 3 * mx * S2 / n + 2 * mx ** 3
        m4 = S4 / n - 4 * mx * S3 / n + 6 * mx ** 2 * S2 / n - 3 * mx ** 4
        sk = m3 / m2 ** 1.5
        ku = m4 / m2 ** 2
        cov0 = (SX0 - S1 * S1[:, :1] / n) / (n - 1)
        rho = cov0 / (sd * sd[:, :1])
    cum = eq[:, :, 1:] / eq[:, :, :1] - 1
    return dict(P=P, M=M, T=T, n=n, mean=mean, var=var_s, sd=sd, SR=SR, sk=sk, ku=ku, cov0=cov0, rho=rho, cum=cum)


def _wrap(ok, mo, limb5=True):
    """Add limbs 1, 2, 3 (first-change path: curve points >= 60 and >= 20) and limb 5; pad day 1."""
    n = mo["n"]
    pts = n + 1
    base = (pts >= C.ld.MIN_CHALLENGER_SESSIONS) & (pts >= C.ld.MIN_DWELL)
    ok = ok & base
    if limb5:
        ok = ok & (mo["cum"][:, 1:, :] > mo["cum"][:, :1, :])
    out = np.zeros((mo["P"], mo["M"] - 1, mo["T"]), bool)
    out[:, :, 1:] = ok
    return out


def dsr_ok(mo, var, N):
    """Limb 4 with a given spread `var` of per-period Sharpes ((P,K,n) or broadcastable) and N
    (scalar or broadcastable); same validity rules as overfit.dsr_of / common.fast_pass."""
    n = mo["n"]
    SR, sk, ku, sd = mo["SR"][:, 1:], mo["sk"][:, 1:], mo["ku"][:, 1:], mo["sd"][:, 1:]
    coef = emax_coef(N)
    with np.errstate(divide="ignore", invalid="ignore"):
        emax = np.sqrt(var) * coef
        den = 1 - sk * SR + (ku - 1) / 4 * SR ** 2
        z = (SR - emax) * np.sqrt(n - 1) / np.sqrt(den)
        return (n >= 3) & (sd > 1e-15) & (den > 0) & np.isfinite(z) & (z >= C.Z95)


def memmel_z(mo):
    """Spec 21 default: (SR_c - SR_i) / sqrt(V/T), V = 2 - 2 rho + 0.5 (SR_c^2 + SR_i^2 - 2 SR_c SR_i rho^2)
    (Memmel 2003), per-period Sharpes, T = number of returns, rho the observed correlation."""
    n = mo["n"]
    a, b, r = mo["SR"][:, 1:], mo["SR"][:, :1], mo["rho"][:, 1:]
    with np.errstate(divide="ignore", invalid="ignore"):
        V = 2 - 2 * r + 0.5 * (a * a + b * b - 2 * a * b * r * r)
        z = (a - b) / np.sqrt(V / n)
    valid = (n >= 3) & (mo["sd"][:, 1:] > 0) & (mo["sd"][:, :1] > 0) & (V > 0)
    return np.where(valid, z, -np.inf)


def scaled_t(mo):
    """Spec 21 second candidate: challenger scaled by sd(incumbent)/sd(challenger), paired t on the
    daily difference. Returns (t, df)."""
    n = mo["n"]
    k = mo["sd"][:, :1] / mo["sd"][:, 1:]
    with np.errstate(divide="ignore", invalid="ignore"):
        md = k * mo["mean"][:, 1:] - mo["mean"][:, :1]
        vd = k * k * mo["var"][:, 1:] + mo["var"][:, :1] - 2 * k * mo["cov0"][:, 1:]
        t = md / np.sqrt(vd / n)
    valid = (n >= 3) & (mo["sd"][:, 1:] > 0) & (mo["sd"][:, :1] > 0) & (vd > 0)
    return np.where(valid, t, -np.inf), n - 1


def avg_link_clusters(corr, cut=UNLIKE_CUT):
    """engine/trials.py clusters(), on a correlation matrix."""
    n = len(corr)
    groups = [[i] for i in range(n)]
    while len(groups) > 1:
        best, pair = None, None
        for x in range(len(groups)):
            for y in range(x + 1, len(groups)):
                avg = sum(corr[i][j] for i in groups[x] for j in groups[y]) / (len(groups[x]) * len(groups[y]))
                if best is None or avg > best:
                    best, pair = avg, (x, y)
        if best < cut:
            break
        x, y = pair
        groups[x] = groups[x] + groups[y]
        del groups[y]
    return len(groups)


def true_corr(M, rho):
    """The harness's structure: series 0 = rule in force; candidates rho with it, rho^2 with each other."""
    c = np.full((M, M), rho * rho)
    c[0, :] = c[:, 0] = rho
    np.fill_diagonal(c, 1.0)
    return c


def all_variants(eq, K, rho, Ns_coded, m_list=(None, 39, 168), neff_fixed=11, obf=None):
    """{variant label: (P, K, T) pass matrix}. Ns_coded = N as coded (K+1). m None = K."""
    out = {}
    for N in (Ns_coded, 168):
        out[f"V0|N={N}"] = C.fast_pass(eq, N)[0]
    mo = moments(eq)
    M = K + 1
    n = mo["n"]
    # paired tests
    zm = memmel_z(mo)
    ts, df = scaled_t(mo)
    for m in m_list:
        mm = K if m is None else m
        lab = "m=K" if m is None else f"m={m}"
        okm = zm > zcrit(ALPHA / mm)
        out[f"V1|{lab}"] = _wrap(okm, mo, True)
        out[f"V1no5|{lab}"] = _wrap(okm, mo, False)
        out[f"V1s|{lab}"] = _wrap(ts > t_crit(ALPHA / mm, df), mo, True)
    # S3-A options
    SR = mo["SR"]
    vall = np.var(SR, axis=1, ddof=1)[:, None, :]
    floor = 1.0 / (n - 1)
    va = np.maximum(vall, floor)
    for N in (Ns_coded, 168):
        out[f"V3a|N={N}"] = _wrap(dsr_ok(mo, va, N), mo, True)
    neff_fwd = avg_link_clusters(true_corr(M, rho))
    for lab, N in ((f"Neff_fwd={neff_fwd}", neff_fwd), (f"Neff={neff_fixed}", neff_fixed)):
        out[f"V3b|{lab}"] = _wrap(dsr_ok(mo, va, N), mo, True)
    # (c): spread of the others; refuse when the others hold fewer than Q_UNLIKE clusters
    tc = true_corr(M, rho)
    for N in (Ns_coded, 168):
        if M - 1 < 2:
            out[f"V3c|N={N}"] = np.zeros((mo["P"], K, mo["T"]), bool)
            continue
        s1 = SR.sum(1, keepdims=True); s2 = (SR * SR).sum(1, keepdims=True)
        a = SR[:, 1:]
        vo = (s2 - a * a - (s1 - a) ** 2 / (M - 1)) / (M - 2)
        ok = dsr_ok(mo, np.maximum(vo, 0), N)
        for j in range(1, M):
            idx = [i for i in range(M) if i != j]
            if avg_link_clusters(tc[np.ix_(idx, idx)]) < Q_UNLIKE:
                ok[:, j - 1, :] = False
        out[f"V3c|N={N}"] = _wrap(ok, mo, True)
    # V4: OBF-type spending, looks at 60/120/250/500 only (illustration)
    if obf is not None:
        for m in (None, 168):
            mm = K if m is None else m
            lab = "m=K" if m is None else f"m={m}"
            b = obf[mm]["z_bounds"]
            ok = np.zeros_like(zm, bool)
            for s, c in zip(LOOKS, b):
                i = s - 2                     # curve point s = index s-2 on the returns axis
                if i < zm.shape[2]:
                    ok[:, :, i] = zm[:, :, i] > c
            out[f"V4|{lab}"] = _wrap(ok, mo, True)
    return out
