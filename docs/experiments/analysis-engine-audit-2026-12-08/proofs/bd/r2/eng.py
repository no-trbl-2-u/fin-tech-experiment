"""Round 2 engine: the whole change process (not only the first change). Synthetic returns only.

Reuses implementer A's code by import (bd/a/lib.py, bd/a/bounds.py, A's saved bounds.json), which in turn
imports the SIM harness (proofs/sim-opus/common.py) by path. Nothing under bd/a or bd/b is edited.

Conventions
- Curve points (sessions) t = 1..T, eq[..., t-1]. Return i (i = 1..T-1) runs from point i to point i+1.
- Each day t the loop looks at every challenger k (every series other than the rule in force, that exists
  by then). Limbs kept: 1 (challenger curve has >= 60 points), 2+3 (last change >= 20 sessions back),
  5 (challenger's return over its own curve beats the fixed day-one shadow = series 0 over the same
  sessions; series 0 itself therefore never passes), 6 not fragile. Limb 4 is the design.
- Paired data for (challenger k, rule in force c): returns i in [w, t-1], w = max(start_k, start_c, wb), where
  start_k is the point a rule's curve starts (1 = back-filled) and wb is the session of the last change for
  "restart" designs (1 otherwise).
- Clock of a challenger (spending boundary index, one-look session): restart designs t - w + 1; keep designs
  t - start_k + 1 (its own forward sessions, clock and spent error never reset).
- If several challengers pass on one day, the one with the largest design statistic becomes the rule in force.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(os.path.dirname(HERE), "a")
sys.path.insert(0, A)
import lib  # noqa: E402  (A's designs; imports the SIM harness)
import bounds as BD  # noqa: E402

C = lib.C
ALPHA = 0.05
SQ = lib.SQ
TMAX = 4000
LOG2 = math.log(2)

_BT = {}


def obf_row(m, H=504):
    """Boundary by clock (points) for OBF-type spending, level 0.05/m, looks 60..H; inf elsewhere."""
    key = (m, H)
    if key in _BT:
        return _BT[key]
    saved = lib.load_bounds()
    k = f"OBF|H={H}|m={m}"
    cache = os.path.join(HERE, "bounds_extra.json")
    extra = json.load(open(cache)) if os.path.exists(cache) else {}
    if k in saved:
        c = saved[k]
    elif k in extra:
        c = extra[k]
    else:
        c = [None if not np.isfinite(v) else float(v) for v in BD.boundaries("OBF", ALPHA / m, H)[1]]
        extra[k] = c
        json.dump(extra, open(cache, "w"))
    row = np.full(TMAX, np.inf)
    row[60:H + 1] = [np.inf if v is None else v for v in c]
    _BT[key] = row
    return row


def zc(m):
    return lib.zcrit(ALPHA / m)


def b0_mats(eq, N):
    """Today's limb 4 (+ limbs 1-3 by points, limb 5) for every series: ok, z (P, M, T) at index t-1."""
    out, zz = C.fast_pass(eq, N)
    P, M, T = eq.shape
    ok = np.zeros((P, M, T), bool)
    z = np.full((P, M, T), -np.inf)
    ok[:, 1:] = out
    z[:, 1:] = np.where(np.isfinite(zz), zz, -np.inf)
    return ok, z


def b0_growing(eq, avail, Nfun, prefix_only=None):
    """B0 when rules join over time: at day t the forward file holds the series with avail <= t (a prefix,
    since rules are added in order); the spread of Sharpes is over those. Nfun(t) -> N at t.
    prefix_only: use only the first `prefix_only` series (scored-from-s reading: later rules have no spread)."""
    P, M, T = eq.shape
    ok = np.zeros((P, M, T), bool)
    z = np.full((P, M, T), -np.inf)
    ts = np.arange(1, T + 1)
    if prefix_only:
        cnt = np.full(T, prefix_only)
    else:
        cnt = np.array([(avail <= t).sum() for t in ts])
    Ns = np.array([Nfun(t) for t in ts])
    keys = sorted(set(zip(cnt.tolist(), Ns.tolist())))
    for c_, N in keys:
        days = np.where((cnt == c_) & (Ns == N))[0]          # indices t-1
        hi = days.max() + 1
        o, zz = b0_mats(eq[:, :c_, :hi], N)
        ok[:, :c_, days] = o[:, :, days]
        z[:, :c_, days] = zz[:, :, days]
    return ok, z


class Design:
    def __init__(self, name, kind, restart=False, d=0.2, tau=1.0, L=504, H=504, vol=False, ret=False,
                 ret_lead=0.01):
        self.name, self.kind, self.restart = name, kind, restart
        self.d, self.tau, self.L, self.H = d, tau, L, H
        self.vol, self.ret, self.ret_lead = vol, ret, ret_lead


def front_designs():
    D = [Design("B0", "B0"), Design("B1", "B1")]
    for tag, kind in (("F1", "OBF"), ("F2", "MIX"), ("F3", "OBFd"), ("F4", "ONE")):
        D.append(Design(tag + "a", kind, restart=True))
        D.append(Design(tag + "b", kind, restart=False))
    return D


def simulate(eq, designs, m_t, start=None, avail=None, b0=None, stop_first=False):
    """Run the change process for each design. m_t: int array, index t (len T+1). b0: (ok, z) for B0.
    Returns {name: inforce (P, T+1) int16 (rule in force after day t's decision; index 0 unused)}."""
    P, M, T = eq.shape
    R = eq[:, :, 1:] / eq[:, :, :-1] - 1                       # R[..., i-1] = return i
    Sc1 = np.zeros((P, M, T)); Sc1[..., 1:] = np.cumsum(R, 2)  # Sc1[..., j] = sum of returns 1..j
    Sc2 = np.zeros((P, M, T)); Sc2[..., 1:] = np.cumsum(R * R, 2)
    start = np.ones(M, int) if start is None else np.asarray(start, int)
    avail = np.ones(M, int) if avail is None else np.asarray(avail, int)
    base_k = eq[:, np.arange(M), start - 1]                     # (P, M)
    base_0 = eq[:, 0, start - 1]                                # shadow over the same sessions
    L5 = (eq / base_k[:, :, None]) > (eq[:, :1, :] / base_0[:, :, None])
    L5[:, 0, :] = False
    ar = np.arange(P)
    mvals = sorted(set(int(x) for x in m_t[1:]))
    rows = {}
    for D in designs:
        if D.kind in ("OBF", "OBFd"):
            rows[D.H] = {m: obf_row(m, D.H) for m in mvals}
    st = {}
    for D in designs:
        st[D.name] = dict(cur=np.zeros(P, int), last=np.zeros(P, int), wb=np.ones(P, int),
                          Xs=np.zeros((P, M)), inf=np.zeros((P, T + 1), np.int16), done=np.zeros(P, bool))
    kidx = np.arange(M)[None, :]
    for t in range(2, T + 1):
        i = t - 1
        m = int(m_t[t])
        Rt = R[:, :, i - 1]
        for D in designs:
            s = st[D.name]
            cur, last, wb, Xs = s["cur"], s["last"], s["wb"], s["Xs"]
            w = np.maximum(np.maximum(start[None, :], start[cur][:, None]), wb[:, None])
            Xs += Rt[ar, cur][:, None] * Rt * (w <= i)
            dwell = (last == 0) | (t - last >= 20)
            elig = (t >= avail)[None, :] & ((t - start + 1) >= 60)[None, :] & L5[:, :, t - 1] & (kidx != cur[:, None]) \
                & dwell[:, None]
            if stop_first:
                elig &= ~s["done"][:, None]
            if not elig.any():
                s["inf"][:, t] = cur
                continue
            if D.kind == "B0":
                pas = elig & b0[0][:, :, t - 1]
                score = b0[1][:, :, t - 1]
            else:
                n = (t - w).astype(float)
                g1 = np.take_along_axis(Sc1, (w - 1)[:, :, None], 2)[:, :, 0]
                g2 = np.take_along_axis(Sc2, (w - 1)[:, :, None], 2)[:, :, 0]
                s1k = Sc1[:, :, t - 1] - g1
                s2k = Sc2[:, :, t - 1] - g2
                c1 = Sc1[ar, cur]                                   # (P, T)
                c2 = Sc2[ar, cur]
                s1c = c1[:, t - 1][:, None] - np.take_along_axis(c1, w - 1, 1)
                s2c = c2[:, t - 1][:, None] - np.take_along_axis(c2, w - 1, 1)
                with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                    mk, mc = s1k / n, s1c / n
                    vk = (s2k - s1k * mk) / (n - 1)
                    vc = (s2c - s1c * mc) / (n - 1)
                    sdk, sdc = np.sqrt(np.maximum(vk, 0)), np.sqrt(np.maximum(vc, 0))
                    cov = (Xs - s1k * s1c / n) / (n - 1)
                    a = np.where(sdk > 0, mk / sdk, 0.0)
                    b = np.where(sdc > 0, mc / sdc, 0.0)
                    r = cov / (sdk * sdc)
                    okv = (n >= 3) & (sdk > 0) & (sdc > 0)
                    x = a - b
                    if D.kind in ("B1", "OBF", "OBFd", "ONE"):
                        Vm = 2 - 2 * r + 0.5 * (a * a + b * b - 2 * a * b * r * r)
                        okv = okv & (Vm > 1e-12)
                        se = np.sqrt(Vm / n)
                        zM = np.where(okv, x / se, -np.inf)
                    if D.kind in ("OBF", "OBFd", "ONE"):
                        clock = (t - w + 1) if D.restart else (t - start + 1)[None, :] + 0 * w
                    if D.kind == "B1":
                        pas = zM > zc(m); score = zM
                    elif D.kind == "OBF":
                        bnd = rows[D.H][m][np.minimum(clock, TMAX - 1)]
                        pas = zM >= bnd; score = zM
                    elif D.kind == "OBFd":
                        bnd = rows[D.H][m][np.minimum(clock, TMAX - 1)]
                        zd = np.where(okv, (x - D.d / SQ) / se, -np.inf)
                        pas = zd >= bnd; score = zd
                    elif D.kind == "ONE":
                        pas = (clock == D.L) & (zM > zc(m)); score = zM
                    elif D.kind == "MIX":
                        s2 = 2 - 2 * r
                        okv = okv & (s2 > 1e-12)
                        z5 = np.where(okv, x * np.sqrt(n / s2), -np.inf)
                        lg = lib.msprt_log(np.where(z5 > 0, z5, 0.0), n, np.where(okv, s2, 1.0), D.tau / SQ)
                        pas = (z5 > 0) & (lg >= math.log(m / ALPHA)); score = z5
                    if D.vol:
                        q = sdk / sdc
                        pas = pas & (q >= 0.5) & (q <= 2.0)
                    if D.ret:
                        md = mk - mc
                        vd = vk + vc - 2 * cov
                        okd = okv & (vd > 0)
                        zr = np.where(okd, (md - D.ret_lead / 252) / np.sqrt(vd / n), -np.inf)
                        if D.kind == "MIX":
                            lr = lib.msprt_log(np.where(zr > 0, zr, 0.0), n, np.ones_like(n), D.tau / SQ)
                            pas = pas & (zr > 0) & (lr >= math.log(m / ALPHA))
                        else:
                            pas = pas & (zr >= bnd)
                pas = pas & okv
            pas &= elig
            anyp = pas.any(1)
            if anyp.any():
                sc = np.where(pas, score, -np.inf)
                best = sc.argmax(1)
                ch = np.where(anyp)[0]
                for p in ch:
                    c2_ = best[p]
                    cur[p] = c2_
                    last[p] = t
                    s["done"][p] = True
                    if D.restart:
                        wb[p] = t
                        Xs[p] = 0.0
                    else:
                        wk = np.minimum(np.maximum(np.maximum(start, start[c2_]), wb[p]), t)
                        prod = R[p, c2_, :t - 1][None, :] * R[p, :, :t - 1]
                        cs = np.zeros((M, t)); cs[:, 1:] = np.cumsum(prod, 1)
                        Xs[p] = cs[:, t - 1] - cs[np.arange(M), wk - 1]
            s["inf"][:, t] = cur
    return {k: v["inf"] for k, v in st.items()}


def gen_segments(rng, P, M, segs, rho):
    """Curves with Sharpes that change over time: segs = [(points_or_returns, srs), ...]. The first segment
    gives L points via C.gen_equity; each later one adds L returns from a fresh C.gen_equity draw on the same
    rng, continuing the curve (as A's gen_paths does) and rounded to cents."""
    L0, s0 = segs[0]
    eq = C.gen_equity(rng, P, M, L0, s0, rho)
    for L, srs in segs[1:]:
        e2 = C.gen_equity(rng, P, M, L + 1, srs, rho)
        r2 = e2[:, :, 1:] / e2[:, :, :-1] - 1
        ext = np.round(eq[:, :, -1:] * np.cumprod(1 + r2, axis=2), 2)
        eq = np.concatenate([eq, ext], axis=2)
    return eq


def curve_from_returns(r):
    """(…, n) returns -> (…, n+1) curve from $2,000 rounded to cents (as the forward file holds them)."""
    e = np.empty(r.shape[:-1] + (r.shape[-1] + 1,))
    e[..., 0] = 2000.0
    e[..., 1:] = 2000.0 * np.cumprod(1 + r, axis=-1)
    return np.round(e, 2)


def _moments_all(eq):
    """Per-series pieces of common.fast_pass (same formulas), computed once: SR, sk, ku, sd on the returns
    axis (index j = j+1 returns = point j+2)."""
    P, M, T = eq.shape
    R = eq[:, :, 1:] / eq[:, :, :-1] - 1
    c = R[:, :, :1]
    X = R - c
    n = np.arange(1, T, dtype=float)
    S1 = np.cumsum(X, 2); S2 = np.cumsum(X * X, 2); S3 = np.cumsum(X ** 3, 2); S4 = np.cumsum(X ** 4, 2)
    with np.errstate(divide="ignore", invalid="ignore"):
        mx = S1 / n
        var_s = (S2 - S1 * mx) / (n - 1)
        sd = np.sqrt(np.maximum(var_s, 0))
        SR = np.where(sd > 0, (mx + c) / sd, 0.0)
        m2 = S2 / n - mx ** 2
        m3 = S3 / n - 3 * mx * S2 / n + 2 * mx ** 3
        m4 = S4 / n - 4 * mx * S3 / n + 6 * mx ** 2 * S2 / n - 3 * mx ** 4
        sk = m3 / m2 ** 1.5
        ku = m4 / m2 ** 2
    return n, SR, sk, ku, sd


def b0_growing_fast(eq, avail, Nfun, prefix_only=None):
    """Same result as b0_growing (checked in check_b0.py), computed from one pass of moments."""
    P, M, T = eq.shape
    n, SR, sk, ku, sd = _moments_all(eq)
    ok = np.zeros((P, M, T), bool)
    z = np.full((P, M, T), -np.inf)
    ts = np.arange(1, T + 1)
    cnt = np.full(T, prefix_only) if prefix_only else np.array([(avail <= t).sum() for t in ts])
    Ns = np.array([Nfun(t) for t in ts])
    cum = eq[:, :, 1:] / eq[:, :, :1] - 1
    for c_, N in sorted(set(zip(cnt.tolist(), Ns.tolist()))):
        days = np.where((cnt == c_) & (Ns == N))[0]          # point index t-1
        days = days[days >= 1]
        j = days - 1                                         # returns-axis index
        if len(j) == 0:
            continue
        srj = SR[:, :c_, j]
        with np.errstate(divide="ignore", invalid="ignore"):
            vSR = np.var(srj, axis=1, ddof=1)
            emax = np.sqrt(vSR) * C.emax_coef(N)
            den = 1 - sk[:, :c_, j] * srj + (ku[:, :c_, j] - 1) / 4 * srj ** 2
            zz = (srj - emax[:, None, :]) * np.sqrt(n[j] - 1) / np.sqrt(den)
        dok = (n[j] >= 3) & (sd[:, :c_, j] > 1e-15) & (den > 0) & (zz >= C.Z95)
        sh = cum[:, 1:c_, j] > cum[:, :1, j]
        pts = n[j] + 1
        okk = dok[:, 1:] & sh & (pts >= C.ld.MIN_CHALLENGER_SESSIONS) & (pts >= C.ld.MIN_DWELL)
        ok[:, 1:c_, days] = okk
        valid = (n[j] >= 3) & (sd[:, :c_, j] > 1e-15) & (den > 0)
        z[:, 1:c_, days] = np.where(valid[:, 1:] & np.isfinite(zz[:, 1:]), zz[:, 1:], -np.inf)
    return ok, z
