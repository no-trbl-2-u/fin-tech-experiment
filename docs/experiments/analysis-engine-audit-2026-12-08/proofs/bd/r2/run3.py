"""Items 3, 5 and 6 (first change; K=1 except the lucky family). Synthetic returns only.
PYTHONPATH=<repo root> python run3.py <3|5|6>  -> res3_<item>.json
1,000 paths a cell. Seeds: item 3 12201-12204, item 5 12301-12302 (gaming) and 12311-12314 (power),
item 6 12401-12409."""
import json, math, os, sys, time
import numpy as np
import eng
C, lib = eng.C, eng.lib
V = lib.V
item = sys.argv[1]
PATHS = int(os.environ.get("R2_PATHS", 1000))
D = eng.Design
BASE = [D("B0", "B0"), D("B1", "B1"), D("F1", "OBF"), D("F2", "MIX"), D("F3", "OBFd"), D("F4", "ONE")]


def first_of(inf):
    a = inf[:, 1:]
    ch = a != 0
    return np.where(ch.any(1), ch.argmax(1) + 1, np.inf)


def run(eq, designs, K):
    b0 = eng.b0_mats(eq, K + 1) if any(d.kind == "B0" for d in designs) else None
    inf = eng.simulate(eq, designs, np.full(eq.shape[2] + 1, K), b0=b0, stop_first=True)
    return {k: first_of(v) for k, v in inf.items()}


def batches(builder, seed, designs, K, P_b=500):
    rng = np.random.default_rng(seed)
    out = {d.name: [] for d in designs}
    eqs = []
    left = PATHS
    while left:
        P = min(P_b, left)
        eq = builder(rng, P)
        for k, v in run(eq, designs, K).items():
            out[k].append(v)
        eqs.append(eq)
        left -= P
    return {k: np.concatenate(v) for k, v in out.items()}, eqs


def from_r(r0, rc):
    return np.stack([eng.curve_from_returns(r0), eng.curve_from_returns(rc)], 1)


def base_r0(rng, P, T, S):
    e0 = C.gen_equity(rng, P, 1, T, [S], 0.0)[:, 0, :]
    return e0, e0[:, 1:] / e0[:, :-1] - 1


rows = []
t00 = time.time()
if item == "3":
    T = 1510
    for seed, rho, after in ((12201, 0.5, 0.7), (12202, 0.9, 0.7), (12203, 0.5, -0.3), (12204, 0.9, -0.3)):
        bld = lambda rng, P: eng.gen_segments(rng, P, 2, [(121, [0.7, 2.7]), (T - 121, [0.7, after])], rho)
        f, eqs = batches(bld, seed, BASE, 1)
        eq = np.concatenate(eqs)
        R = eq[:, :, 1:] / eq[:, :, :-1] - 1
        for nm, fs in f.items():
            row = {"item": 3, "seed": seed, "rho": rho, "lead_after_120": round(after - 0.7, 2), "design": nm,
                   "paths": len(fs)}
            for h in (250, 500, 1260):
                row[f"pass_by_{h}"] = round(float(np.mean(fs <= h)), 4)
            ok = np.where(fs <= 1260)[0]
            leads, early = [], 0
            for p in ok:
                s0 = int(fs[p])
                x = R[p, :, s0 - 1:s0 - 1 + 250]
                sr = x.mean(1) / x.std(1, ddof=1) * math.sqrt(252)
                leads.append(sr[1] - sr[0])
            row["passes_by_1260"] = int(len(ok))
            row["mean_realised_lead_250_after"] = round(float(np.mean(leads)), 3) if leads else None
            row["share_of_passes_after_session_120"] = round(float(np.mean(fs[ok] > 121)), 3) if len(ok) else None
            row["median_pass_session"] = float(np.median(fs[ok])) if len(ok) else None
            rows.append(row)
        print("item3", seed, f"{time.time()-t00:.0f}s", flush=True)

elif item == "5":
    T = 1260
    des = []
    for tag, kind in (("F1", "OBF"), ("F2", "MIX")):
        des += [D(tag, kind), D(tag + "+vol", kind, vol=True), D(tag + "+ret", kind, ret=True),
                D(tag + "+both", kind, vol=True, ret=True)]

    def gaming(case, S):
        def b(rng, P):
            e0, r0 = base_r0(rng, P, T, S)
            if case == "i": rc = r0 + 1e-6
            elif case == "ii": rc = 1.5 * r0
            elif case == "iii": rc = 2e-5 + 1e-6 * rng.standard_normal(r0.shape)
            else: rc = r0.copy()
            eq = from_r(r0, rc)
            eq[:, 0] = e0
            if case == "iv": eq[:, 1] = e0
            return eq
        return b
    cells = [("gaming (i) copy + 1e-6 a day", 12301, gaming("i", 0.7)),
             ("gaming (ii) 1.5 x the rule in force", 12301, gaming("ii", 0.7)),
             ("gaming (iii) near cash, rule in force at Sharpe 0", 12302, gaming("iii", 0.0)),
             ("gaming (iv) exact copy", 12301, gaming("iv", 0.7))]
    for seed, cand, rho in ((12311, 1.0, 0.5), (12312, 1.0, 0.9), (12313, 2.0, 0.5), (12314, 2.0, 0.9)):
        cells.append((f"power {cand} vs 0.7, corr {rho}", seed,
                      (lambda cand, rho: lambda rng, P: C.gen_equity(rng, P, 2, T, [0.7, cand], rho))(cand, rho)))
    for name, seed, bld in cells:
        f, _ = batches(bld, seed, des, 1)
        for nm, fs in f.items():
            rows.append({"item": 5, "cell": name, "seed": seed, "design": nm, "paths": len(fs),
                         **{f"pass_by_{h}": round(float(np.mean(fs <= h)), 4) for h in (250, 500, 1260)}})
        print("item5", name, f"{time.time()-t00:.0f}s", flush=True)

elif item == "6":
    T = 1260

    def cash5(S):
        def b(rng, P):
            e0, r0 = base_r0(rng, P, T, S)
            mask = rng.random(r0.shape) < 0.05
            eq = from_r(r0, np.where(mask, 0.0, r0)); eq[:, 0] = e0
            return eq
        return b

    def lev(rng, P):
        e0, r0 = base_r0(rng, P, T, 0.7)
        L = np.ones_like(r0)
        L[:, 1:] = np.where(r0[:, :-1] > 0, 1.5, 0.5)
        eq = from_r(r0, L * r0); eq[:, 0] = e0
        return eq

    def lucky(ncopies, pool=200):
        def b(rng, P):
            e60 = C.gen_equity(rng, P, pool + 1, 60, [0.7] * (pool + 1), 0.9)
            mo = V.moments(e60)
            z = V.memmel_z(mo)[:, :, -1]                        # at session 60
            best = z.argmax(1) + 1
            R60 = e60[:, :, 1:] / e60[:, :, :-1] - 1
            e2 = C.gen_equity(rng, P, 2, T - 59, [0.7, 0.7], 0.9)
            r2 = e2[:, :, 1:] / e2[:, :, :-1] - 1
            ar = np.arange(P)
            r0 = np.concatenate([R60[:, 0], r2[:, 0]], 1)
            rl = np.concatenate([R60[ar, best], r2[:, 1]], 1)
            if ncopies == 1:
                cs = [rl]
            else:
                cs = [rl + 1e-4 * rng.standard_normal(rl.shape) for _ in range(ncopies)]
            return np.stack([eng.curve_from_returns(r0)] + [eng.curve_from_returns(c) for c in cs], 1)
        return b

    def ar21(phi, rho, lag=21):
        def b(rng, P):
            n = T - 1
            z0 = rng.standard_normal((P, n))
            e = rng.standard_normal((P, n))
            x = e.copy()
            c = math.sqrt(1 - phi * phi)
            for t in range(lag, n):
                x[:, t] = phi * x[:, t - lag] + c * e[:, t]
            zc = rho * z0 + math.sqrt(1 - rho * rho) * x
            mu = 0.7 / math.sqrt(C.DAYS) * C.SD_D
            return from_r(mu + C.SD_D * z0, mu + C.SD_D * zc)
        return b
    cells = [("cash on a random 5% of days (rule in force at 0.7)", 12401, cash5(0.7), 1),
             ("cash on a random 5% of days (rule in force at 0)", 12402, cash5(0.0), 1),
             ("leverage 1.5 / 0.5 on the sign of yesterday", 12403, lev, 1),
             ("lucky pick of 200 at session 60, one copy", 12404, lucky(1), 1),
             ("lucky pick of 200 at session 60, 20 near-copies (m=K=20)", 12405, lucky(20), 20),
             ("monthly pattern AR(21) 0.3, corr 0.9", 12406, ar21(0.3, 0.9), 1),
             ("monthly pattern AR(21) 0.5, corr 0.9", 12407, ar21(0.5, 0.9), 1),
             ("monthly pattern AR(21) 0.5, corr 0.5", 12408, ar21(0.5, 0.5), 1)]
    for name, seed, bld, K in cells:
        f, eqs = batches(bld, seed, BASE, K, P_b=500 if K == 1 else 100)
        for nm, fs in f.items():
            rows.append({"item": 6, "cell": name, "seed": seed, "K": K, "design": nm, "paths": len(fs),
                         **{f"pass_by_{h}": round(float(np.mean(fs <= h)), 4) for h in (250, 500, 1260)}})
        print("item6", name, f"{time.time()-t00:.0f}s", flush=True)
json.dump({"rows": rows, "seconds": round(time.time() - t00)}, open(os.path.join(eng.HERE, f"res3_{item}.json"), "w"), indent=1)
print("done", round(time.time() - t00))
