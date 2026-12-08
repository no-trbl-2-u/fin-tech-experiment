"""Bar design search (section BD): replacements for limb 4 of the ADR-0036 evidence bar, vectorised.
Synthetic returns only.

Harness imported by path (not copied), PYTHONPATH = repo root:
  proofs/sim-opus/common.py   gen_equity, fast_pass, first_day, ld (limb constants)
  proofs/sim-paired/variants.py moments (per-day Sharpe, sd, correlation with series 0, cumulative return)

Every design keeps limbs 1-3 (curve points >= 60 and >= 20, first-change path) and limb 5 (cumulative return
beats series 0 = the shadow), limb 6 False (not fragile), exactly as SIM2's _wrap. A design replaces limb 4 only.
Axis convention: index k on the returns axis = k+1 returns = curve point (session) k+2.
"""
import math
import os
import sys
from statistics import NormalDist

import numpy as np

REPO = os.environ.get("REPO", "/home/user/fin-tech-experiment")
SP = os.path.join(REPO, "docs/experiments/analysis-engine-audit-2026-12-08/proofs/sim-paired")
sys.path.insert(0, SP)
import variants as V  # noqa: E402

C = V.C
ND = NormalDist()
ALPHA = 0.05
SQ = math.sqrt(252.0)
HERE = os.path.dirname(os.path.abspath(__file__))
MIN_PTS = max(C.ld.MIN_CHALLENGER_SESSIONS, C.ld.MIN_DWELL)   # 60
WIN = 60          # B10 confirmation window
TAUS = (0.5, 1.0)  # B5 mixture width (yearly Sharpe lead)
FLOORS = (0.2, 0.5)
NW_LAGS = (5, 10)
B9_PRIOR = 0.5
B9_LEVELS = (0.95, 0.99)
LOOK_L = (126, 252, 504)


def zcrit(a):
    return ND.inv_cdf(1 - a)


# ---------- normal cdf for arrays (A&S 7.1.26, |err| < 1.5e-7), used only where the argument is >= 0 ----------
def ncdf_pos(x):
    x = np.maximum(x, 0.0) / math.sqrt(2)
    t = 1 / (1 + 0.3275911 * x)
    y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-x * x)
    return 0.5 * (1 + y)


def msprt_log(z, n, sig2, tau_d):
    """log of the one-sided normal-mixture likelihood ratio (half-normal prior of scale tau_d on the daily mean
    of the volatility-scaled difference, variance sig2): log 2 + log Phi(z sqrt(r/(1+r))) + z^2 r / (2(1+r))
    - log(1+r)/2, r = n tau^2 / sig2. Only meaningful for z > 0 (for z <= 0 the ratio is below 1)."""
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        r = n * tau_d * tau_d / sig2
        q = r / (1 + r)
        return math.log(2) + np.log(ncdf_pos(z * np.sqrt(q))) + z * z * q / 2 - 0.5 * np.log1p(r)


# ---------- paths ----------
def gen_paths(rng, rng2, P, M, T0, T, srs, rho, dist="normal", phi=0.1):
    """First T0 curve points exactly as C.gen_equity(rng, P, M, T0, ...) (so SIM/SIM2 cells reproduce);
    points T0+1..T continue the curve with returns of a second gen_equity draw from rng2 (rounded to cents)."""
    eq = C.gen_equity(rng, P, M, T0, srs, rho, dist, phi=phi)
    if T > T0:
        e2 = C.gen_equity(rng2, P, M, T - T0 + 1, srs, rho, dist, phi=phi)
        r2 = e2[:, :, 1:] / e2[:, :, :-1] - 1
        ext = np.round(eq[:, :, -1:] * np.cumprod(1 + r2, axis=2), 2)
        eq = np.concatenate([eq, ext], axis=2)
    return eq


# ---------- statistics ----------
def stats(eq, nw_lags=NW_LAGS, win=WIN):
    mo = V.moments(eq)
    n = mo["n"]
    P, M, T = eq.shape
    a, b, r = mo["SR"][:, 1:], mo["SR"][:, :1], mo["rho"][:, 1:]
    sdc, sdi = mo["sd"][:, 1:], mo["sd"][:, :1]
    st = {"n": n, "K": M - 1, "P": P, "T": T}
    with np.errstate(divide="ignore", invalid="ignore"):
        Vm = 2 - 2 * r + 0.5 * (a * a + b * b - 2 * a * b * r * r)
        ok = (n >= 3) & (sdc > 0) & (sdi > 0)
        vM = ok & (Vm > 1e-12)
        x = a - b                                   # per-day Sharpe lead = mean of the scaled difference
        s2 = 2 - 2 * r                              # sample variance of the scaled difference
        v5 = ok & (s2 > 1e-12)
        st["x"] = np.where(ok, x, 0.0)
        st["Vm"] = np.where(vM, Vm, np.nan)
        st["zM"] = np.where(vM, x / np.sqrt(Vm / n), -np.inf)
        st["s2"] = np.where(v5, s2, np.nan)
        st["z5"] = np.where(v5, x * np.sqrt(n / s2), -np.inf)
    pts = n + 1
    st["elig"] = (pts >= MIN_PTS)[None, None, :] & (mo["cum"][:, 1:, :] > mo["cum"][:, :1, :])
    # Newey-West variance of the scaled difference d_t = X_c,t / sd_c(n) - X_i,t / sd_i(n), Bartlett weights
    if nw_lags:
        R = eq[:, :, 1:] / eq[:, :, :-1] - 1
        X = R - R[:, :, :1]
        Xc, Xi = X[:, 1:], X[:, :1]
        S1c, S1i = np.cumsum(Xc, 2), np.cumsum(Xi, 2)
        with np.errstate(divide="ignore", invalid="ignore"):
            aa, bb = 1 / sdc, 1 / sdi
            dbar = (aa * S1c - bb * S1i) / n
            gam = {}
            for j in range(1, max(nw_lags) + 1):
                def lagsum(u, v):           # sum_{t=j+1..n} u_t v_{t-j}, as a function of n (index n-1)
                    out = np.zeros(np.broadcast_shapes(u.shape, v.shape))
                    out[..., j:] = np.cumsum(u[..., j:] * v[..., :-j], 2)
                    return out
                cross = aa * aa * lagsum(Xc, Xc) + bb * bb * lagsum(Xi, Xi) - aa * bb * (lagsum(Xc, Xi) + lagsum(Xi, Xc))
                S1cj = np.zeros_like(S1c); S1cj[..., j:] = S1c[..., :-j]          # S1c(n-j)
                S1ij = np.zeros_like(S1i); S1ij[..., j:] = S1i[..., :-j]
                late = aa * (S1c - S1c[..., j - 1:j]) - bb * (S1i - S1i[..., j - 1:j])
                early = aa * S1cj - bb * S1ij
                g = (cross - dbar * (late + early) + (n - j) * dbar * dbar) / (n - 1)
                g[..., :j + 1] = 0.0
                gam[j] = g
            for L in nw_lags:
                v = s2 + 2 * sum((1 - j / (L + 1)) * gam[j] for j in range(1, L + 1))
                good = ok & (v > 1e-12)
                st[f"nw{L}"] = np.where(good, v, np.nan)
                st[f"zNW{L}"] = np.where(good, x * np.sqrt(n / v), -np.inf)
    # B10: Memmel z on the last `win` returns alone (index k uses returns k-win+1..k)
    if win:
        R = eq[:, :, 1:] / eq[:, :, :-1] - 1
        c0 = R[:, :, :1]
        X = R - c0

        def wsum(u):
            cs = np.cumsum(u, 2)
            out = np.full(cs.shape, np.nan)
            out[..., win - 1] = cs[..., win - 1]
            out[..., win:] = cs[..., win:] - cs[..., :-win]
            return out
        s1, s2w = wsum(X), wsum(X * X)
        sx0 = wsum(X * X[:, :1])
        with np.errstate(divide="ignore", invalid="ignore"):
            mx = s1 / win
            var = (s2w - s1 * mx) / (win - 1)
            sd = np.sqrt(np.maximum(var, 0))
            SR = np.where(sd > 0, (mx + c0) / sd, 0.0)
            cov = (sx0 - s1 * s1[:, :1] / win) / (win - 1)
            rw = cov / (sd * sd[:, :1])
            aw, bw, rr = SR[:, 1:], SR[:, :1], rw[:, 1:]
            Vw = 2 - 2 * rr + 0.5 * (aw * aw + bw * bw - 2 * aw * bw * rr * rr)
            good = (sd[:, 1:] > 0) & (sd[:, :1] > 0) & (Vw > 1e-12)
            st["zwin"] = np.where(good, (aw - bw) / np.sqrt(Vw / win), -np.inf)
    return st


def first_session(ok):
    """(P, K, n) bool on the returns axis -> first passing session (curve points), inf if never."""
    anyp = ok.any(axis=2)
    idx = ok.argmax(axis=2).astype(float) + 2
    idx[~anyp] = np.inf
    return idx


def bnd_array(c, n_ret):
    """Boundary list for sessions 60..H -> array over the returns axis (inf outside the looks)."""
    out = np.full(n_ret, np.inf)
    c = np.array([np.inf if v is None else v for v in c])
    k0 = 60 - 2
    L = min(len(c), n_ret - k0)
    if L > 0:
        out[k0:k0 + L] = c[:L]
    return out


def confirm_first(pass1, zwin, elig, crit, win=WIN):
    """B10 state machine. pass1: B1 passes on the data so far (all limbs). A pass at index s opens a window;
    at index s+win the Memmel z of returns s+1..s+win alone must exceed crit and limb 5 hold on the full data
    (that is the change). If the window fails the challenger waits for the next B1 pass (which may be that day)."""
    P, K, n = pass1.shape
    start = np.full((P, K), -1, dtype=np.int64)
    first = np.full((P, K), np.inf)
    done = np.zeros((P, K), bool)
    for k in range(n):
        due = (start >= 0) & (start + win == k) & ~done
        if due.any():
            okc = due & (zwin[:, :, k] > crit) & elig[:, :, k]
            first[okc] = k + 2
            done |= okc
            start[due & ~okc] = -1
        newp = (start < 0) & pass1[:, :, k] & ~done
        start[newp] = k
    return first


def run_designs(eq, bnds, ms=("K", 168), b0=True):
    """{design label: (P, K) first passing session}."""
    st = stats(eq)
    K, n = st["K"], st["n"]
    nret = len(n)
    elig = st["elig"]
    out = {}
    if b0:
        out["B0|N=K+1"] = C.first_day(C.fast_pass(eq, K + 1)[0])
        out["B0|N=168"] = C.first_day(C.fast_pass(eq, 168)[0])
    x, zM, z5, Vm, s2 = st["x"], st["zM"], st["z5"], st["Vm"], st["s2"]
    fs = lambda ok: first_session(ok & elig)
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        for m in ms:
            mm = K if m == "K" else m
            lab = f"m={m}"
            a = ALPHA / mm
            zc = zcrit(a)
            p1 = (zM > zc) & elig
            out[f"B1|{lab}"] = first_session(p1)
            for fam, tag in (("OBF", "B2"), ("POC", "B3")):
                for H in (252, 504):
                    bb = bnd_array(bnds[f"{fam}|H={H}|m={mm}"], nret)
                    out[f"{tag}|H={H}|{lab}"] = fs(zM >= bb)
            for L in LOOK_L:
                ok = np.zeros(zM.shape, bool)
                if L - 2 < nret:
                    ok[:, :, L - 2] = zM[:, :, L - 2] > zc
                out[f"B4|L={L}|{lab}"] = fs(ok)
            thr = math.log(mm / ALPHA)
            for tau in TAUS:
                td = tau / SQ
                out[f"B5|tau={tau}|{lab}"] = fs((z5 > 0) & (msprt_log(z5, n, s2, td) >= thr))
            # B7: floors, on B2 (OBF, H=504) and B5 (both widths)
            b504 = bnd_array(bnds[f"OBF|H=504|m={mm}"], nret)
            for d in FLOORS:
                dd = d / SQ
                zMd = (x - dd) / np.sqrt(Vm / n)
                z5d = (x - dd) * np.sqrt(n / s2)
                out[f"B7a|B2 H=504|d={d}|{lab}"] = fs((zM >= b504) & (x >= dd))
                out[f"B7b|B2 H=504|d={d}|{lab}"] = fs(zMd >= b504)
                for tau in TAUS:
                    td = tau / SQ
                    out[f"B7a|B5 tau={tau}|d={d}|{lab}"] = fs((z5 > 0) & (msprt_log(z5, n, s2, td) >= thr) & (x >= dd))
                    out[f"B7b|B5 tau={tau}|d={d}|{lab}"] = fs((z5d > 0) & (msprt_log(z5d, n, s2, td) >= thr))
            # B8: Newey-West variance in place of the independent-days variance
            for L in NW_LAGS:
                zN, vN = st[f"zNW{L}"], st[f"nw{L}"]
                out[f"B8|B2 H=504|lag={L}|{lab}"] = fs(zN >= b504)
                for tau in TAUS:
                    out[f"B8|B5 tau={tau}|lag={L}|{lab}"] = fs((zN > 0) & (msprt_log(zN, n, vN, tau / SQ) >= thr))
            # B10: B1 then confirmation on the next 60 sessions alone
            out[f"B10|{lab}"] = confirm_first(p1, st["zwin"], elig, zc)
        # B9: Bayesian, prior N(0, 0.5^2) on the yearly lead, Memmel likelihood; no m
        t0 = B9_PRIOR / SQ
        zB = zM / np.sqrt(1 + Vm / (n * t0 * t0))
        for lev in B9_LEVELS:
            out[f"B9|p={lev}"] = fs(zB >= zcrit(1 - lev))
    return out


def load_bounds():
    import json
    return json.load(open(os.path.join(HERE, "bounds.json")))
