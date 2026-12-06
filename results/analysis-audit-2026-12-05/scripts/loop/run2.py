import sys, json, math, statistics
sys.path.insert(0, "/tmp/claude-0/s/334031442525/scratchpad/audit/loop")
import numpy as np, fastsim as F, nullgen as N
from datetime import date, timedelta
P = N.real_params(); hist_dates = list(P["dates"]); n0 = len(hist_dates); D = 252
fd = []; d = date(2026, 12, 3)
while len(fd) < D:
    if d.weekday() < 5: fd.append(d)
    d += timedelta(days=1)
dates = hist_dates + fd; cal = F.Cal(dates); n = len(dates)
CANDS = [("SPY","buyhold",None,None),("QQQ","buyhold",None,None),("QQQ","buyhold",None,0.15),("SPY","buyhold",None,0.15),
         ("QQQ","trend_weekly",26,None),("SPY","trend_weekly",26,None),("QQQ","trend_weekly",26,0.15),("QQQ","tsmom",12,None)]
START = CANDS.index(("QQQ","buyhold",None,0.15))
nd = statistics.NormalDist()
def zcrit(m): return nd.inv_cdf(1 - 0.05 / (2 * max(1, m)))
Z154, Z1, Z8 = zcrit(154), zcrit(1), zcrit(8)
def gen_path(kind, rng):
    if kind == "grw":
        a = N.grw(P, n - 1, rng); return a
    rs, rq = N.block_shuffle(P, n0 - 1, rng); rs2, rq2 = N.block_shuffle(P, n0 - 1, rng)
    return np.concatenate([rs, rs2[:D]]), np.concatenate([rq, rq2[:D]])
def tstat(a, b):   # scorecard: daily leads of rule over bench, t = mean/(sd/sqrt(k))
    lead = a - b; k = len(lead)
    if k < 2: return 0.0
    sd = lead.std(ddof=1)
    return lead.mean() / (sd / math.sqrt(k)) if sd > 1e-12 else 0.0
def run(kind, seeds, margin_pol):
    out = []
    for seed in range(seeds):
        rng = np.random.default_rng(5000 + seed)
        rs_, rq_ = gen_path(kind, rng)
        so, sc = N.to_prices(rs_); qo, qc = N.to_prices(rq_)
        cl = {"SPY": sc, "QQQ": qc}; op = {"SPY": so, "QQQ": qo}
        eqs = []
        for (sym, s, k, vt) in CANDS:
            w = F.signal(cl[sym], cal, s, k)
            if vt is not None: w = w * F.vol_scale(F.rolling_vol(cl[sym]), cal, vt)
            eqs.append(F.simulate_o(cl[sym], op[sym], w))
        R = np.array([e[1:] / e[:-1] - 1 for e in eqs])[:, n0 - 1:]      # forward-day returns (D of them: days n0..n-1)
        B = (sc[1:] / sc[:-1] - 1)[n0 - 1:]
        cum = np.cumprod(1 + R, axis=1); bcum = np.cumprod(1 + B)
        rec = {}
        # ---- loop policy: per forward day d decide for next day
        cur = START; switches = []; path = []
        for dd in range(D):
            path.append(R[cur, dd])
            days = dd + 1
            lead = int(np.argmax(cum[:, dd]))
            if margin_pol == "pure":
                ok = cum[lead, dd] > cum[cur, dd] and lead != cur
            else:   # prudent human-like: >=20 days and leader ahead by >=2 points
                ok = days >= 20 and lead != cur and cum[lead, dd] - cum[cur, dd] >= 0.02
            if ok and dd + 1 < D:
                switches.append((dd, cur, lead)); cur = lead
        path = np.array(path)
        for H in (5, 20, 60, 126, 252):
            rec[f"loop_minus_hold_{H}"] = float(np.prod(1 + path[:H]) - cum[START, H - 1])
            rec[f"loop_minus_spy_{H}"] = float(np.prod(1 + path[:H]) - bcum[H - 1])
            rec[f"hold_minus_spy_{H}"] = float(cum[START, H - 1] - bcum[H - 1])
            rec[f"loop_minus_avg_{H}"] = float(np.prod(1 + path[:H]) - cum[:, H - 1].mean())
            rec[f"nsw_{H}"] = sum(1 for s in switches if s[0] < H)
            rec[f"leader_ahead_{H}"] = bool(cum[:, H - 1].max() > bcum[H - 1])
            rec[f"any_ahead_{H}"] = bool((cum[:, H - 1] > bcum[H - 1]).any())
            ld = int(np.argmax(cum[:, H - 1]))
            t = tstat(R[ld, :H], B[:H])
            rec[f"t_leader_{H}"] = float(t)
        # post-switch 20d helped rate (new minus old over next 20 days, if available)
        hel = []
        for (dd, old, new) in switches:
            if dd + 21 <= D:
                a = np.prod(1 + R[new, dd + 1:dd + 21]) - np.prod(1 + R[old, dd + 1:dd + 21]); hel.append(a)
        rec["post_switch_20d_diffs"] = [float(x) for x in hel]
        rec["pre_switch_lead"] = [float(cum[new, dd] - cum[old, dd]) for (dd, old, new) in switches]
        # peeking: any day d in 60..252 where leader's t > zcrit, for z m=1, 8, 154
        ts = []
        for dd in range(59, D):
            ld = int(np.argmax(cum[:, dd])); ts.append(tstat(R[ld, :dd + 1], B[:dd + 1]))
        ts = np.array(ts); rec["peek_max_t"] = float(ts.max())
        # t of the *rule in use under the loop* (the one the dashboard luck panel would show)
        out.append(rec)
    return out
res = {}
for kind in ("grw", "shuffle"):
    for pol in ("pure", "prudent"):
        res[f"{kind}_{pol}"] = run(kind, 300, pol); print(kind, pol, "done", flush=True)
json.dump({"res": res, "Z154": Z154, "Z1": Z1, "Z8": Z8}, open("run2.json", "w"))
print(Z154, Z1, Z8)
