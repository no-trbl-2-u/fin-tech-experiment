"""Group-sequential spending boundaries for daily looks (synthetic study, no data).

Looks on every session s = 60..H; information at a look = returns seen = s - 1; t = (s-1)/(H-1).
Spending functions (one-sided, Lan and DeMets 1983):
  OBF-type:    a(t) = 2 - 2 Phi(z_{1-a/2} / sqrt t)
  Pocock-type: a(t) = a ln(1 + (e - 1) t)
Boundaries by recursive numerical integration (Armitage, McPherson and Rowe 1969) of the sum W_n of
iid N(0,1) increments on a uniform grid; the increment between two looks is one return, so each step is a
convolution with an N(0,1) kernel. Boundary on the z scale: reject at look k when W/sqrt(n_k) >= c_k.

python bounds.py  -> bounds.json (boundaries) and the Monte Carlo size check (bounds_size.json).
"""
import json
import math
import os
import sys
import time
from statistics import NormalDist

import numpy as np

ND = NormalDist()
HERE = os.path.dirname(os.path.abspath(__file__))
FIRST = 60


def spend(fam, alpha, t):
    if fam == "OBF":
        za = ND.inv_cdf(1 - alpha / 2)
        return 2 - 2 * ND.cdf(za / math.sqrt(t))
    if fam == "POC":
        return alpha * math.log(1 + (math.e - 1) * t)
    raise ValueError(fam)


def boundaries(fam, alpha, H, h=0.025):
    sess = np.arange(FIRST, H + 1)
    n = sess - 1.0
    nH = n[-1]
    t = n / nH
    sdH = math.sqrt(nH)
    x = np.arange(-9 * sdH, 9 * sdH, h)
    kx = np.arange(-9.0, 9.0 + h / 2, h)
    ker = np.exp(-kx * kx / 2) / math.sqrt(2 * math.pi) * h
    f = np.exp(-x * x / (2 * n[0])) / math.sqrt(2 * math.pi * n[0])
    c_out, spent = [], 0.0
    for k in range(len(n)):
        if k > 0:
            f = np.convolve(f, ker, mode="same")
        target = spend(fam, alpha, t[k]) - spent
        sq = math.sqrt(n[k])
        if target <= 1e-300:
            c = math.inf
        else:
            # rectangle cells [x_i - h/2, x_i + h/2]; tail(b) = mass of cells above b, linear inside a cell
            G = np.cumsum((f * h)[::-1])[::-1]          # G[i] = mass of cells i..end
            tot_tail = target
            # find i with G[i] >= target > G[i+1]
            idx = np.searchsorted(-G, -tot_tail, side="right") - 1
            if idx < 0 or idx >= len(x) - 2 or G[idx] < tot_tail:
                c = ND.inv_cdf(1 - target)               # beyond the grid: plain normal tail
                b = c * sq
            else:
                above = G[idx + 1]
                cellm = f[idx] * h
                frac = (tot_tail - above) / cellm         # share of cell idx above b
                b = x[idx] + h / 2 - frac * h
                c = b / sq
            if b < x[-1] - h:
                j = np.searchsorted(x + h / 2, b)          # cell containing b
                keep = (b - (x[j] - h / 2)) / h
                f = f.copy()
                f[j + 1:] = 0.0
                f[j] *= max(0.0, min(1.0, keep))
        spent = spend(fam, alpha, t[k])
        c_out.append(c)
    return sess, np.array(c_out)


def all_bounds(ms=(1, 5, 20, 168), Hs=(252, 504), fams=("OBF", "POC")):
    out = {}
    for fam in fams:
        for H in Hs:
            for m in ms:
                s, c = boundaries(fam, 0.05 / m, H)
                out[f"{fam}|H={H}|m={m}"] = [None if not np.isfinite(v) else float(v) for v in c]
    return out


def mc_size(c, H, paths=400_000, seed=0, batch=20_000):
    """P(any look s=60..H has W_{s-1}/sqrt(s-1) >= c_s) for iid N(0,1) increments."""
    rng = np.random.default_rng(seed)
    cc = np.array([np.inf if v is None else v for v in c])
    n = np.arange(FIRST, H + 1) - 1.0
    hit = 0
    done = 0
    while done < paths:
        P = min(batch, paths - done)
        W = np.cumsum(rng.standard_normal((P, H - 1), dtype=np.float32), axis=1, dtype=np.float64)
        Z = W[:, FIRST - 2:] / np.sqrt(n)
        hit += int((Z >= cc).any(axis=1).sum())
        done += P
    p = hit / paths
    return {"size": p, "se": math.sqrt(max(p * (1 - p), 1e-12) / paths), "paths": paths, "seed": seed}


if __name__ == "__main__":
    t0 = time.time()
    B = all_bounds()
    print("bounds", round(time.time() - t0), "s", flush=True)
    json.dump(B, open(os.path.join(HERE, "bounds.json"), "w"))
    if len(sys.argv) > 1 and sys.argv[1] == "nosize":
        sys.exit()
    size = {}
    seed = 50
    for k, c in B.items():
        seed += 1
        H = int(k.split("|")[1][2:])
        m = int(k.split("|")[2][2:])
        paths = 400_000 if m < 168 else 2_000_000
        r = mc_size(c, H, paths=paths, seed=seed)
        r["alpha"] = 0.05 / m
        r["first_c"] = c[0]
        r["last_c"] = c[-1]
        size[k] = r
        print(k, r, flush=True)
    json.dump({"size_check": size, "seconds": round(time.time() - t0)}, open(os.path.join(HERE, "bounds_size.json"), "w"),
              indent=1)
