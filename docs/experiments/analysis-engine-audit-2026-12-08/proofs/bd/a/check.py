"""Checks of lib.py against slow plain-Python versions (standard library only, lists and loops).
PYTHONPATH=<repo root> python check.py -> check.json. Seed 20261209.

1. Statistics at 400 random (path, challenger, day) points: Memmel z, scaled-difference z, the mixture
   likelihood ratio (closed form in lib against direct numerical integration over the mixing prior here),
   Newey-West variance (lags 5, 10), shifted statistics (B7b), B9 posterior probability, 60-session window z.
2. First passing session of every design but B0 on whole paths, recomputed day by day in plain Python.
"""
import json
import math
import os
import random

import numpy as np

import lib

ND = lib.ND
SQ = lib.SQ
rng = np.random.default_rng(20261209)
B = lib.load_bounds()


def mean(v):
    return sum(v) / len(v)


def sd(v):
    m = mean(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def corr(u, v):
    mu, mv = mean(u), mean(v)
    return sum((a - mu) * (b - mv) for a, b in zip(u, v)) / (len(u) - 1) / (sd(u) * sd(v))


def py_stats(rc, ri):
    n = len(rc)
    a, b = mean(rc) / sd(rc), mean(ri) / sd(ri)
    r = corr(rc, ri)
    Vm = 2 - 2 * r + 0.5 * (a * a + b * b - 2 * a * b * r * r)
    d = [x / sd(rc) - y / sd(ri) for x, y in zip(rc, ri)]
    s2 = sd(d) ** 2
    return {"n": n, "x": a - b, "Vm": Vm, "zM": (a - b) / math.sqrt(Vm / n), "s2": s2,
            "z5": mean(d) / math.sqrt(s2 / n), "d": d}


def py_nw(d, L):
    n = len(d)
    m = mean(d)
    g = lambda j: sum((d[t] - m) * (d[t - j] - m) for t in range(j, n)) / (n - 1)
    return g(0) + 2 * sum((1 - j / (L + 1)) * g(j) for j in range(1, L + 1))


def py_loglam(xbar, n, s2, tau_d, grid=20000):
    """log of int_0^inf exp(theta S/s2 - n theta^2/(2 s2)) 2 phi(theta/tau)/tau dtheta, S = n xbar, by
    the trapezoid rule on [0, theta_max] with log-sum-exp."""
    S = n * xbar
    prec = n / s2 + 1 / tau_d ** 2
    mu = (S / s2) / prec
    hi = max(mu, 0) + 12 / math.sqrt(prec)
    h = hi / grid
    logs = []
    for k in range(grid + 1):
        th = k * h
        w = 0.5 if k in (0, grid) else 1.0
        logs.append(th * S / s2 - n * th * th / (2 * s2) + math.log(2 / (tau_d * math.sqrt(2 * math.pi))) - th * th / (2 * tau_d ** 2) + math.log(w * h))
    mx = max(logs)
    return mx + math.log(sum(math.exp(v - mx) for v in logs))


out = {}
# ---------- 1. statistics at random points ----------
P, K, T = 6, 3, 700
eq = lib.gen_paths(rng, np.random.default_rng(1), P, K + 1, 500, T, [0.7, 0.7, 1.5, 0.3], 0.9)
st = lib.stats(eq)
R = eq[:, :, 1:] / eq[:, :, :-1] - 1
random.seed(20261209)
gaps = {k: 0.0 for k in ("zM", "z5", "loglam_tau0.5", "loglam_tau1.0", "nw5", "nw10", "zMd", "z5d", "B9", "zwin")}
cases = 0
for _ in range(400):
    p, j, k = random.randrange(P), random.randrange(K), random.randrange(70, T - 1)
    rc, ri = list(R[p, j + 1, :k + 1]), list(R[p, 0, :k + 1])
    s = py_stats(rc, ri)
    n = s["n"]
    cases += 1
    gaps["zM"] = max(gaps["zM"], abs(s["zM"] - st["zM"][p, j, k]))
    gaps["z5"] = max(gaps["z5"], abs(s["z5"] - st["z5"][p, j, k]))
    if s["z5"] > 0:
        for tau in (0.5, 1.0):
            ref = py_loglam(s["x"], n, s["s2"], tau / SQ)
            mine = float(lib.msprt_log(np.array(st["z5"][p, j, k]), n, st["s2"][p, j, k], tau / SQ))
            gaps[f"loglam_tau{tau}"] = max(gaps[f"loglam_tau{tau}"], abs(ref - mine))
    for L in (5, 10):
        gaps[f"nw{L}"] = max(gaps[f"nw{L}"], abs(py_nw(s["d"], L) - st[f"nw{L}"][p, j, k]) / py_nw(s["d"], L))
    dd = 0.5 / SQ
    zMd = (s["x"] - dd) / math.sqrt(s["Vm"] / n)
    gaps["zMd"] = max(gaps["zMd"], abs(zMd - (st["x"][p, j, k] - dd) / math.sqrt(st["Vm"][p, j, k] / n)))
    z5d = (mean(s["d"]) - dd) / math.sqrt(s["s2"] / n)
    gaps["z5d"] = max(gaps["z5d"], abs(z5d - (st["x"][p, j, k] - dd) * math.sqrt(n / st["s2"][p, j, k])))
    # B9: conjugate normal posterior of the daily lead, prior sd 0.5/sqrt(252), likelihood x ~ N(theta, Vm/n)
    t0 = 0.5 / SQ
    pv = 1 / (1 / t0 ** 2 + n / s["Vm"])
    pm = pv * s["x"] * n / s["Vm"]
    prob = ND.cdf(pm / math.sqrt(pv))
    mine = ND.cdf(st["zM"][p, j, k] / math.sqrt(1 + st["Vm"][p, j, k] / (n * t0 * t0)))
    gaps["B9"] = max(gaps["B9"], abs(prob - mine))
    if k >= 59:
        w = py_stats(list(R[p, j + 1, k - 59:k + 1]), list(R[p, 0, k - 59:k + 1]))
        gaps["zwin"] = max(gaps["zwin"], abs(w["zM"] - st["zwin"][p, j, k]))
out["statistics_vs_plain_python"] = {"cases": cases, "max_abs_gap": {k: float(v) for k, v in gaps.items()},
                                     "note": "nw gaps are relative; loglam is closed form vs numerical integration"}
print(out, flush=True)

# ---------- 2. first passing session of every design on whole paths ----------
P, K, T = 8, 1, 560
eq = lib.gen_paths(rng, np.random.default_rng(2), P, K + 1, 500, T, [0.7, 1.8], 0.9)
fast = lib.run_designs(eq, B, b0=False)
R = eq[:, :, 1:] / eq[:, :, :-1] - 1
cum = eq[:, :, 1:] / eq[:, :, :1] - 1


def bnd(fam, H, m, s):
    c = B[f"{fam}|H={H}|m={m}"]
    if s < 60 or s > H:
        return math.inf
    v = c[s - 60]
    return math.inf if v is None else v


def slow_first(p, j):
    """{label: first session} for path p, challenger j (1-based series), by plain loops; m = K or 168."""
    res = {}
    state = {}
    for k in range(58, T - 1):
        s = k + 2
        rc, ri = list(R[p, j, :k + 1]), list(R[p, 0, :k + 1])
        q = py_stats(rc, ri)
        n = q["n"]
        l5 = cum[p, j, k] > cum[p, 0, k]
        dec = {}
        LL = {}
        if q["z5"] > 0:
            for tau in (0.5, 1.0):
                LL[tau] = py_loglam(q["x"], n, q["s2"], tau / SQ, 1500)
        nwv = {L: py_nw(q["d"], L) for L in (5, 10)}
        for tau in (0.5, 1.0):
            for d in (0.2, 0.5):
                if q["x"] > d / SQ:
                    LL[(tau, d)] = py_loglam(q["x"] - d / SQ, n, q["s2"], tau / SQ, 1500)
            for L in (5, 10):
                if q["x"] > 0:
                    LL[(tau, "nw", L)] = py_loglam(q["x"], n, nwv[L], tau / SQ, 1500)
        for m in ("K", 168):
            mm = K if m == "K" else m
            lab = f"m={m}"
            zc = ND.inv_cdf(1 - 0.05 / mm)
            dec[f"B1|{lab}"] = q["zM"] > zc
            for fam, tag in (("OBF", "B2"), ("POC", "B3")):
                for H in (252, 504):
                    dec[f"{tag}|H={H}|{lab}"] = q["zM"] >= bnd(fam, H, mm, s)
            for L in (126, 252, 504):
                dec[f"B4|L={L}|{lab}"] = s == L and q["zM"] > zc
            thr = math.log(mm / 0.05)
            lam = {}
            for tau in (0.5, 1.0):
                lam[tau] = q["z5"] > 0 and LL[tau] >= thr
                dec[f"B5|tau={tau}|{lab}"] = lam[tau]
            for d in (0.2, 0.5):
                dd = d / SQ
                b5 = bnd("OBF", 504, mm, s)
                dec[f"B7a|B2 H=504|d={d}|{lab}"] = q["zM"] >= b5 and q["x"] >= dd
                dec[f"B7b|B2 H=504|d={d}|{lab}"] = (q["x"] - dd) / math.sqrt(q["Vm"] / n) >= b5
                for tau in (0.5, 1.0):
                    dec[f"B7a|B5 tau={tau}|d={d}|{lab}"] = lam[tau] and q["x"] >= dd
                    dec[f"B7b|B5 tau={tau}|d={d}|{lab}"] = q["x"] > dd and LL[(tau, d)] >= thr
            for L in (5, 10):
                v = nwv[L]
                zn = q["x"] / math.sqrt(v / n)
                dec[f"B8|B2 H=504|lag={L}|{lab}"] = zn >= bnd("OBF", 504, mm, s)
                for tau in (0.5, 1.0):
                    dec[f"B8|B5 tau={tau}|lag={L}|{lab}"] = zn > 0 and LL[(tau, "nw", L)] >= thr
            # B10
            st_ = state.setdefault(lab, {"start": None, "done": False})
            if not st_["done"]:
                if st_["start"] is not None and k == st_["start"] + 60:
                    w = py_stats(list(R[p, j, k - 59:k + 1]), list(R[p, 0, k - 59:k + 1]))
                    if w["zM"] > zc and l5:
                        st_["done"] = True
                        res[f"B10|{lab}"] = s
                    else:
                        st_["start"] = None
                if not st_["done"] and st_["start"] is None and q["zM"] > zc and l5:
                    st_["start"] = k
        t0 = 0.5 / SQ
        zb = q["zM"] / math.sqrt(1 + q["Vm"] / (n * t0 * t0))
        for lev in (0.95, 0.99):
            dec[f"B9|p={lev}"] = zb >= ND.inv_cdf(lev)
        for lab, v in dec.items():
            if v and l5 and lab not in res:
                res[lab] = s
    return res


agree = tot = 0
mism = []
for p in range(P):
    for j in range(1, K + 1):
        sl = slow_first(p, j)
        for lab, f in fast.items():
            a = f[p, j - 1]
            b = sl.get(lab, math.inf)
            tot += 1
            if a == b:
                agree += 1
            else:
                mism.append([lab, p, j, float(a), float(b)])
out["first_session_vs_plain_python"] = {"paths": P, "challengers": K, "sessions": T, "comparisons": tot,
                                        "agree": agree, "mismatches": mism[:30],
                                        "passes_seen": int(sum(np.isfinite(v).sum() for v in fast.values()))}
print(out["first_session_vs_plain_python"], flush=True)
json.dump(out, open(os.path.join(lib.HERE, "check.json"), "w"), indent=1)
