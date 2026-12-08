"""Check the multi-change engine against a slow direct version (window statistics recomputed from the raw
returns each day, no running sums), on paths built to change rule several times.
PYTHONPATH=<repo root> python check_slow.py"""
import json, math, os
import numpy as np
import eng
lib = eng.lib

def slow(eq, D, m, b0=None):
    P, M, T = eq.shape
    R = eq[:, :, 1:] / eq[:, :, :-1] - 1
    row = eng.obf_row(m, D.H) if D.kind in ("OBF", "OBFd") else None
    out = np.zeros((P, T + 1), int)
    for p in range(P):
        cur, last, wb = 0, 0, 1
        for t in range(2, T + 1):
            best, bs = None, -math.inf
            if last == 0 or t - last >= 20:
                for k in range(M):
                    if k == cur or k == 0 or t < 60:
                        continue
                    if not eq[p, k, t - 1] / eq[p, k, 0] > eq[p, 0, t - 1] / eq[p, 0, 0]:
                        continue
                    if D.kind == "B0":
                        if b0[0][p, k, t - 1] and b0[1][p, k, t - 1] > bs:
                            best, bs = k, b0[1][p, k, t - 1]
                        continue
                    w = wb if D.restart else 1
                    xk, xc = R[p, k, w - 1:t - 1], R[p, cur, w - 1:t - 1]
                    n = len(xk)
                    if n < 3: continue
                    sk, sc = xk.std(ddof=1), xc.std(ddof=1)
                    if not (sk > 0 and sc > 0): continue
                    a, b = xk.mean() / sk, xc.mean() / sc
                    r = np.corrcoef(xk, xc)[0, 1]
                    V = 2 - 2 * r + 0.5 * (a * a + b * b - 2 * a * b * r * r)
                    clock = (t - w + 1) if D.restart else t
                    ok, s = False, None
                    if D.kind in ("B1", "OBF", "OBFd", "ONE"):
                        if V <= 1e-12: continue
                        z = (a - b) / math.sqrt(V / n)
                        if D.kind == "B1": ok, s = z > lib.zcrit(0.05 / m), z
                        if D.kind == "OBF": ok, s = z >= row[clock] if clock < len(row) else False, z
                        if D.kind == "OBFd":
                            z = (a - b - D.d / lib.SQ) / math.sqrt(V / n)
                            ok, s = z >= row[clock] if clock < len(row) else False, z
                        if D.kind == "ONE": ok, s = clock == D.L and z > lib.zcrit(0.05 / m), z
                    else:
                        s2 = 2 - 2 * r
                        if s2 <= 1e-12: continue
                        z = (a - b) * math.sqrt(n / s2)
                        # direct numerical mixture (half-normal prior), not the closed form
                        td = D.tau / lib.SQ
                        mu = np.linspace(0, 12 * td, 6001)
                        dens = 2 * np.exp(-mu * mu / (2 * td * td)) / (math.sqrt(2 * math.pi) * td)
                        xbar = (a - b)
                        ll = n * (mu * xbar - mu * mu / 2) / s2
                        lam = np.trapezoid(dens * np.exp(ll), mu)
                        ok, s = z > 0 and lam >= m / 0.05, z
                    if ok and s > bs:
                        best, bs = k, s
            if best is not None:
                cur, last = best, t
                if D.restart: wb = t
            out[p, t] = cur
    return out

rng = np.random.default_rng(777)
P, M, T = 6, 6, 700
eq = eng.C.gen_equity(rng, P, M, T, [0.7, 2.5, 4.0, 1.5, 3.0, 0.7], 0.9)
designs = eng.front_designs()
b0 = eng.b0_mats(eq, M)
fast = eng.simulate(eq, designs, np.full(T + 1, 1), b0=b0)
res = {}
for D in designs:
    s = slow(eq, D, 1, b0)
    agree = float(np.mean(s[:, 2:] == fast[D.name][:, 2:]))
    nch = int((np.diff(s[:, 1:], axis=1) != 0).sum())
    res[D.name] = {"agree_share_of_path_days": agree, "changes_in_slow_version": nch}
    print(D.name, res[D.name], flush=True)
json.dump({"seed": 777, "paths": P, "series": M, "sessions": T, "m": 1, "rows": res},
          open(os.path.join(eng.HERE, "check_slow.json"), "w"), indent=1)
