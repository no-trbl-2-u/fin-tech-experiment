"""Slow plain-Python versions of every new statistic vs the vectorised ones (>= 200 cases each), plus
first-pass day agreement for every design on 12 paths. Writes checks.json."""
import json, math, random
import numpy as np
from statistics import NormalDist
import bdlib as B
ND = NormalDist()
rng = np.random.default_rng(777)
K, T = 2, 540
eq = B.C.gen_equity(rng, 40, K + 1, T, [0.7, 0.7, 1.0], 0.5)
eqt = B.C.gen_equity(rng, 6, K + 1, T, [0.7, 0.7, 1.0], 0.9, "ar", phi=0.1)  # some autocorrelation for NW
eq = np.concatenate([eq, eqt])
mo = B.moments(eq)
zn, _ = B.nw_z(eq, 504)

def rets(path, s, n):
    return [path[s][t + 1] / path[s][t] - 1 for t in range(n)]

def msd(x):
    n = len(x); mu = sum(x) / n
    return mu, math.sqrt(sum((v - mu) ** 2 for v in x) / (n - 1))

def slow_stats(path, j, n):
    c, i = rets(path, j, n), rets(path, 0, n)
    mc, sc = msd(c); mi, si = msd(i)
    cov = sum((a - mc) * (b - mi) for a, b in zip(c, i)) / (n - 1)
    rho = cov / (sc * si)
    a, b = mc / sc, mi / si
    V = 2 - 2 * rho + 0.5 * (a * a + b * b - 2 * a * b * rho * rho)
    zM = (a - b) / math.sqrt(V / n)
    # mixture
    out = {"zM": zM}
    V2 = 2 - 2 * rho
    for dl in (0.5, 1.0):
        tau = dl / math.sqrt(252)
        S = n * (a - b)
        w = V2 + n * tau * tau
        ll2 = 0.5 * math.log(V2 / w) + tau * tau * S * S / (2 * V2 * w)
        ll1 = math.log(2) + ll2 + math.log(ND.cdf(tau * S / math.sqrt(V2 * w)))
        out[f"ll{dl}"] = ll1
    se_y = math.sqrt(252 * V / n)
    prec = 1 / 0.25 + 1 / se_y ** 2
    mean = (math.sqrt(252) * (a - b) / se_y ** 2) / prec
    out["post"] = ND.cdf(mean / math.sqrt(1 / prec))
    # NW
    d = [x / sc - y / si for x, y in zip(c, i)]
    db = sum(d) / n
    g = lambda l: sum((d[t] - db) * (d[t - l] - db) for t in range(l, n)) / n
    om = g(0) + 2 * sum((1 - l / 6) * g(l) for l in range(1, 6))
    out["zNW"] = math.sqrt(n) * db / math.sqrt(om)
    out["lead_ann"] = math.sqrt(252) * (a - b)
    return out

res = {k: 0.0 for k in ("zM", "ll0.5", "ll1.0", "post", "zNW", "lead_ann")}
rr = random.Random(5)
cases = 0
for _ in range(260):
    p = rr.randrange(eq.shape[0]); j = rr.randrange(1, K + 1); n = rr.randrange(59, 504)
    s = slow_stats(eq[p], j, n)
    ix = n - 59
    v = {"zM": mo["zM"][p, j - 1, ix], "lead_ann": B.SQ252 * mo["delta"][p, j - 1, ix], "zNW": zn[p, j - 1, ix]}
    ll = B.mix_loglr(mo, 0.5, 1); v["ll0.5"] = ll[p, j - 1, ix]
    ll = B.mix_loglr(mo, 1.0, 1); v["ll1.0"] = ll[p, j - 1, ix]
    se2 = 252.0 * mo["Vm"][p, j - 1, ix] / n
    v["post"] = ND.cdf(mo["zM"][p, j - 1, ix] / math.sqrt(1 + 4 * se2))
    for k in res:
        if k in ("ll0.5", "ll1.0") and not (mo["delta"][p, j - 1, ix] > 0):
            continue   # vectorised sets -inf when the lead is not positive (only positive leads matter)
        res[k] = max(res[k], abs(s[k] - float(v[k])))
    cases += 1
print("stat gaps", res, "cases", cases)

# first-pass agreement for every design on 12 paths (slow: re-compute each day from the returns)
def slow_first(path, j, H=None):
    out = {}
    for name in ("B1K", "B1_168", "B5", "B9"): pass
    return out

designs = B.evaluate(eq[:12], K)
mism = 0; total = 0
for p in range(12):
    for j in (1, 2):
        first = {}
        m_list = (("K", K), ("168", 168))
        cum_c = [path_v / eq[p, j, 0] - 1 for path_v in eq[p, j]]
        cum_0 = [path_v / eq[p, 0, 0] - 1 for path_v in eq[p, 0]]
        for n in range(59, T - 1 + 1):
            if n > T - 1: break
            s = slow_stats(eq[p], j, n)
            l5 = cum_c[n] > cum_0[n]
            for lab, m in m_list:
                zz = ND.inv_cdf(1 - 0.05 / m)
                if s["zM"] > zz and l5: first.setdefault(f"B1|m={lab}", n + 1)
                for H in (252, 504):
                    if n <= H - 1 and s["zM"] > B.bound(m, H)[n - 59] and l5:
                        first.setdefault(f"B2|H={H}|m={lab}", n + 1)
                        if H == 504:
                            for d in (0.2, 0.5):
                                if s["lead_ann"] >= d: first.setdefault(f"B7a|d={d}|B2 H=504|m={lab}", n + 1)
                for L in (252, 504):
                    if n + 1 == L and s["zM"] > zz and l5: first.setdefault(f"B4|L={L}|m={lab}", n + 1)
                for dl in (0.5, 1.0):
                    if s["lead_ann"] > 0 and s[f"ll{dl}"] >= math.log(m / 0.05) and l5:
                        first.setdefault(f"B5|lead={dl}|m={lab}", n + 1)
                if n <= 503 and s["zNW"] > B.bound(m, 504)[n - 59] and l5:
                    first.setdefault(f"B8|NW5|H=504|m={lab}", n + 1)
            for q in (0.95, 0.99):
                if s["post"] >= q and l5: first.setdefault(f"B9|post>={q}", n + 1)
        for lab, v in designs.items():
            if lab.startswith("B0"): continue
            f = first.get(lab, math.inf)
            total += 1
            if f != v[p, j - 1]:
                mism += 1; print("MISMATCH", lab, p, j, f, v[p, j - 1])
print("first-pass compared", total, "mismatches", mism)
json.dump({"stat_max_abs_gap": res, "stat_cases": cases, "first_pass_compared": total, "first_pass_mismatches": mism,
           "designs_checked": [k for k in designs if not k.startswith("B0")]}, open("checks.json", "w"), indent=1)
