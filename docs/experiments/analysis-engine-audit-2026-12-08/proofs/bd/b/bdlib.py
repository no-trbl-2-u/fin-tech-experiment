"""Implementer B: designs B0, B1, B2, B4, B5, B7a, B8, B9 for limb 4 (synthetic data only).
All statistics are my own code; only gen_equity / fast_pass / first_day are imported from the harness."""
import json, math, os, sys
from statistics import NormalDist
import numpy as np

REPO = "/home/user/fin-tech-experiment"
sys.path.insert(0, REPO + "/docs/experiments/analysis-engine-audit-2026-12-08/proofs/sim-opus")
import common as C   # harness (by path): gen_equity, fast_pass, first_day

ND = NormalDist()
HERE = os.path.dirname(os.path.abspath(__file__))
I0 = 58                      # index of n = 59 returns = 60 curve points (limb 1; limb 2 (20) is weaker)
SQ252 = math.sqrt(252.0)


def zc(alpha):
    return ND.inv_cdf(1 - alpha)


# ---------- erfc / Phi (numpy), Numerical Recipes erfcc, fractional error < 1.2e-7 ----------
def erfc_np(x):
    z = np.abs(x)
    t = 1.0 / (1.0 + 0.5 * z)
    r = t * np.exp(-z * z - 1.26551223 + t * (1.00002368 + t * (0.37409196 + t * (0.09678418 + t * (-0.18628806 + t * (0.27886807 + t * (-1.13520398 + t * (1.48851587 + t * (-0.82215223 + t * 0.17087277)))))))))
    return np.where(x >= 0, r, 2.0 - r)


def log_phi_pos(x):
    """log Phi(x) for x >= 0 (Phi in [0.5, 1])."""
    return np.log1p(-0.5 * erfc_np(x / math.sqrt(2.0)) )  # Phi(x) = 1 - 0.5 erfc(x/sqrt2)


# ---------- O'Brien-Fleming-type Lan-DeMets boundary, daily looks n = 59 .. H-1 ----------
def obf_boundary(alpha, H, grid=0.002):
    """One-sided z boundary c_n for looks at n = 59..H-1 returns (curve points 60..H); information t = n/(H-1).
    Spending a(t) = 2 - 2 Phi(z_{1-alpha/2}/sqrt t). Recursive integration of the B-value density on a grid,
    Gaussian step by banded convolution; the boundary at each look is solved so the mass above it equals the
    spending increment."""
    ns = np.arange(59, H)
    ts = ns / (H - 1.0)
    za = ND.inv_cdf(1 - alpha / 2)
    spend = np.array([2 - 2 * ND.cdf(za / math.sqrt(t)) for t in ts])
    s = np.arange(-8.0, 8.0 + grid / 2, grid)
    f = np.exp(-s * s / (2 * ts[0])) / math.sqrt(2 * math.pi * ts[0])
    out, spent = [], 0.0
    prev_dv, ker = None, None
    for k, t in enumerate(ts):
        if k > 0:
            dv = t - ts[k - 1]
            if prev_dv is None or abs(dv - prev_dv) > 1e-15:
                W = int(math.ceil(8.5 * math.sqrt(dv) / grid))
                u = np.arange(-W, W + 1) * grid
                ker = np.exp(-u * u / (2 * dv)) / math.sqrt(2 * math.pi * dv) * grid
                prev_dv = dv
            f = np.convolve(f, ker, mode="same")
        target = spend[k] - spent
        spent = spend[k]
        tail = np.cumsum((f * grid)[::-1])[::-1]       # tail[i] = mass of cells i.. (cell i spans s_i +- grid/2)
        i = int(np.argmax(tail <= target)) if (tail <= target).any() else len(s)
        if i == 0:
            b = s[0] - grid / 2
        else:
            tl = tail[i] if i < len(s) else 0.0
            frac = (target - tl) / (f[i - 1] * grid) if f[i - 1] > 0 else 0.0
            frac = min(max(frac, 0.0), 1.0)
            b = s[i - 1] + grid / 2 - frac * grid
            f[i:] = 0.0
            f[i - 1] *= (1 - frac)
        out.append(b / math.sqrt(t))
    return np.array(out)


_BCACHE = {}


def bound(m, H):
    key = (m, H)
    if key not in _BCACHE:
        fn = os.path.join(HERE, f"bound_m{m}_H{H}.json")
        if os.path.exists(fn):
            _BCACHE[key] = np.array(json.load(open(fn)))
        else:
            _BCACHE[key] = obf_boundary(0.05 / m, H)
            json.dump(_BCACHE[key].tolist(), open(fn, "w"))
    return _BCACHE[key]


# ---------- statistics ----------
def moments(eq):
    """Per path, challenger j (1..K) vs series 0, for n = 59 .. T-1 returns (index i <-> n = i + 59):
    SR_c, SR_i (per-period, ddof-1 sd to date), rho, Memmel variance V, Delta = SR_c - SR_i, limb 5 flag."""
    R = eq[:, :, 1:] / eq[:, :, :-1] - 1
    c = R[:, :, :1]
    X = R - c
    n = np.arange(1, R.shape[2] + 1, dtype=float)
    S1 = np.cumsum(X, 2)
    S2 = np.cumsum(X * X, 2)
    SXY = np.cumsum(X[:, 1:] * X[:, :1], 2)
    with np.errstate(all="ignore"):
        mx = S1 / n
        var = (S2 - S1 * mx) / (n - 1)
        sd = np.sqrt(np.maximum(var, 0))
        mean = mx + c
        SR = np.where(sd > 0, mean / sd, np.nan)
        cov = (SXY - S1[:, 1:] * S1[:, :1] / n) / (n - 1)
        rho = cov / (sd[:, 1:] * sd[:, :1])
        a, b = SR[:, 1:], SR[:, :1]
        Vm = 2 - 2 * rho + 0.5 * (a * a + b * b - 2 * a * b * rho * rho)
        delta = a - b
        n_ = n[I0:]
        zM = delta[:, :, I0:] / np.sqrt(Vm[:, :, I0:] / n_)
        valid = (Vm[:, :, I0:] > 0) & np.isfinite(zM)
        zM = np.where(valid, zM, -np.inf)
    cum = eq[:, :, 1:] / eq[:, :, :1] - 1
    lim5 = (cum[:, 1:, I0:] > cum[:, :1, I0:])
    return dict(n=n_, zM=zM, Vm=Vm[:, :, I0:], rho=rho[:, :, I0:], delta=delta[:, :, I0:], lim5=lim5,
                valid=valid, d_ok=np.isfinite(delta[:, :, I0:]))


def nw_z(eq, H, lag=5):
    """z = sqrt(n) * Delta / sqrt(omega), omega = Newey-West (Bartlett, `lag`) long-run variance of the daily
    difference of volatility-scaled returns d_t = r_c,t/sd_c - r_i,t/sd_i (sd to date), n = 59..H-1."""
    R = (eq[:, :, 1:H] / eq[:, :, :H - 1] - 1)
    c = R[:, :, :1]
    X = R - c
    U, W = X[:, 1:], X[:, :1]
    N = R.shape[2]
    n = np.arange(1, N + 1, dtype=float)
    cs = lambda y: np.cumsum(y, 2)
    SU, SW = cs(U), cs(W)
    with np.errstate(all="ignore"):
        mu, mw = SU / n, SW / n
        vu = (cs(U * U) - SU * mu) / (n - 1)
        vw = (cs(W * W) - SW * mw) / (n - 1)
        su, sw = np.sqrt(vu), np.sqrt(vw)
        a, b = 1 / su, 1 / sw
        dbar = a * mu - b * mw
        # gamma_0 numerator: sum (d - dbar)^2 = sum d^2 - n dbar^2
        UU, WW, UW = cs(U * U), cs(W * W), cs(U * W)
        sdd = a * a * UU + b * b * WW - 2 * a * b * UW
        num0 = sdd - n * dbar ** 2
        omega = num0 / n
        for l in range(1, lag + 1):
            def lagprod(y, z):
                out = np.zeros(np.broadcast(y, z).shape)
                out[:, :, l:] = y[:, :, l:] * z[:, :, :-l]
                return cs(out)
            A = lagprod(U, U); B = lagprod(W, W); Cx = lagprod(U, W) + lagprod(W, U)
            sdl = a * a * A + b * b * B - a * b * Cx             # sum_{t>l} d_t d_{t-l}
            def shift(y):                                         # y[n-l]
                out = np.zeros_like(y); out[:, :, l:] = y[:, :, :-l]; return out
            # sum_{t=l+1}^n d_t = D(n) - D(l);  sum_{t=1}^{n-l} d_t = D(n-l);  D = a*SU - b*SW
            Dn = a * SU - b * SW
            Dl = a * SU[:, :, l - 1:l] - b * SW[:, :, l - 1:l]
            Dnl = a * shift(SU) - b * shift(SW)
            numl = sdl - dbar * ((Dn - Dl) + Dnl) + (n - l) * dbar ** 2
            omega = omega + 2 * (1 - l / (lag + 1)) * numl / n
        SRd = (mu + c[:, 1:]) / su - (mw + c[:, :1]) / sw                                   # mean(d) = SR_c - SR_i
        z = np.sqrt(n) * (SRd) / np.sqrt(omega)
        z = np.where((omega > 0) & np.isfinite(z), z, -np.inf)
    return z[:, :, I0:], SRd[:, :, I0:]


def first_pts(ok):
    anyp = ok.any(axis=2)
    idx = ok.argmax(axis=2)
    return np.where(anyp, idx + I0 + 2, np.inf)     # i <-> n = i+59 returns <-> curve point i+60 = idx+I0+2 (I0=58 -> idx+60)


def mix_loglr(mo, tau_ann, m):
    """One-sided (half-normal) normal-mixture SPRT log likelihood ratio on the daily difference of
    volatility-scaled returns: S = n*Delta, V = 2 - 2 rho, tau = yearly lead / sqrt(252)."""
    n = mo["n"]
    tau = tau_ann / SQ252
    with np.errstate(all="ignore"):
        V = 2 - 2 * mo["rho"]
        D = mo["delta"]
        w = V + n * tau * tau
        x = tau * n * D / np.sqrt(V * w)
        ll = math.log(2.0) + 0.5 * np.log(V / w) + (n * n * tau * tau * D * D) / (2 * V * w) + log_phi_pos(np.maximum(x, 0))
        ok = (D > 0) & (V > 0) & np.isfinite(ll)
        return np.where(ok, ll, -np.inf)


def design_specs(K):
    ms = [("K", K), ("168", 168)]
    sp = []
    for N in (K + 1, 168):
        sp.append(("B0", f"N={N}"))
    for lab, m in ms:
        sp.append(("B1", f"m={lab}"))
    for H in (252, 504):
        for lab, m in ms:
            sp.append(("B2", f"H={H}|m={lab}"))
    for L in (252, 504):
        for lab, m in ms:
            sp.append(("B4", f"L={L}|m={lab}"))
    for dl in (0.5, 1.0):
        for lab, m in ms:
            sp.append(("B5", f"lead={dl}|m={lab}"))
    for d in (0.2, 0.5):
        for lab, m in ms:
            sp.append(("B7a", f"d={d}|B2 H=504|m={lab}"))
    for lab, m in ms:
        sp.append(("B8", f"NW5|H=504|m={lab}"))
    for q in (0.95, 0.99):
        sp.append(("B9", f"post>={q}"))
    return sp


def evaluate(eq, K, only=None, want_stat=False):
    """{design label: first curve point (P,K) at which the challenger passes, inf if never}. Limbs 1,2,3,5 as in
    the harness: >= 60 curve points, cumulative return above the rule in force; limb 6 off."""
    T = eq.shape[2]
    res = {}
    mo = moments(eq)
    zM, lim5 = mo["zM"], mo["lim5"]
    nz = zM.shape[2]
    keep = lambda key: only is None or key in only
    msel = lambda lab: K if lab == "K" else 168
    if keep("B0"):
        for N in (K + 1, 168):
            res[f"B0|N={N}"] = C.first_day(C.fast_pass(eq, N)[0])
    for lab in ("K", "168"):
        m = msel(lab)
        z1 = zc(0.05 / m)
        if keep("B1"):
            res[f"B1|m={lab}"] = first_pts((zM > z1) & lim5)
        for H in (252, 504):
            if keep("B2") or keep("B7a"):
                if T >= 60:
                    h = min(H - 59, nz)
                    crit = bound(m, H)[:h]
                    ok2 = (zM[:, :, :h] > crit) & lim5[:, :, :h]
                    if keep("B2"):
                        res[f"B2|H={H}|m={lab}"] = first_pts(ok2)
                    if H == 504 and keep("B7a"):
                        for d in (0.2, 0.5):
                            okd = ok2 & (SQ252 * mo["delta"][:, :, :h] >= d)
                            res[f"B7a|d={d}|B2 H=504|m={lab}"] = first_pts(okd)
        for L in (252, 504):
            if keep("B4"):
                i = L - 60
                out = np.full(zM.shape[:2], np.inf)
                if i < nz:
                    okL = (zM[:, :, i] > z1) & lim5[:, :, i]
                    out[okL] = L
                res[f"B4|L={L}|m={lab}"] = out
        if keep("B5"):
            for dl in (0.5, 1.0):
                ll = mix_loglr(mo, dl, m)
                res[f"B5|lead={dl}|m={lab}"] = first_pts((ll >= math.log(m / 0.05)) & lim5)
        if keep("B8") and T >= 505:
            zn, _ = nw_z(eq, 504)
            h = zn.shape[2]
            crit = bound(m, 504)[:h]
            res[f"B8|NW5|H=504|m={lab}"] = first_pts((zn > crit) & lim5[:, :, :h])
    if keep("B9"):
        n = mo["n"]
        with np.errstate(all="ignore"):
            se2 = 252.0 * mo["Vm"] / n
            for q in (0.95, 0.99):
                ok = (zM >= zc(1 - q) * np.sqrt(1 + 4 * se2)) & np.isfinite(zM) & lim5
                res[f"B9|post>={q}"] = first_pts(ok)
    if want_stat:
        return res, mo
    return res


def run_cell(seed, M, T, srs, rho, batch, paths, dist="normal", only=None, phi=0.1):
    rng = np.random.default_rng(seed)
    K = M - 1
    acc = {}
    left = paths
    while left:
        P = min(batch, left)
        eq = C.gen_equity(rng, P, M, T, srs, rho, dist, phi=phi)
        for k, v in evaluate(eq, K, only).items():
            acc.setdefault(k, []).append(v)
        left -= P
    return {k: np.concatenate(v) for k, v in acc.items()}


def qday(first, q):
    s = np.sort(first)
    v = s[int(math.ceil(q * len(s))) - 1]
    return None if not np.isfinite(v) else int(v)
