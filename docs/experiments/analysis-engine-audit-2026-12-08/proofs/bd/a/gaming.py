"""Table 6: gaming cases through every design (K=1). Synthetic returns only. Seed 9901 (rule in force at
Sharpe 0.7) and 9902 (rule in force at Sharpe 0, for the near-cash case). 200 paths, 1,000 sessions.
Challenger curves are built from the rule in force's cent-rounded curve and rounded to cents again, as the
forward file holds them.
  (i)   copy + 1e-6 a day      (ii) 1.5 x the rule in force's daily returns
  (iii) near cash: 2e-5 a day (4 cents on $2,000) plus noise of sd 1e-6   (iv) exact copy
PYTHONPATH=<repo root> python gaming.py -> res_gaming.json
"""
import json
import os

import numpy as np

import lib

C = lib.C
P, T = 200, 1000
B = lib.load_bounds()


def build(seed, S, case):
    rng = np.random.default_rng(seed)
    e0 = C.gen_equity(rng, P, 1, T, [S], 0.0)[:, 0, :]
    r0 = e0[:, 1:] / e0[:, :-1] - 1
    if case == "i_plus_1e-6":
        rc = r0 + 1e-6
    elif case == "ii_times_1.5":
        rc = 1.5 * r0
    elif case == "iii_near_cash":
        rc = 2e-5 + 1e-6 * rng.standard_normal(r0.shape)
    elif case == "iv_copy":
        rc = r0.copy()
    ec = np.empty_like(e0)
    ec[:, 0] = 2000.0
    ec[:, 1:] = 2000.0 * np.cumprod(1 + rc, axis=1)
    ec = np.round(ec, 2)
    if case == "iv_copy":
        ec = e0.copy()
    return np.stack([e0, ec], 1)


out = {}
for case, seed, S in (("i_plus_1e-6", 9901, 0.7), ("ii_times_1.5", 9901, 0.7), ("iii_near_cash", 9902, 0.0),
                      ("iv_copy", 9901, 0.7)):
    eq = build(seed, S, case)
    st = lib.stats(eq)
    fr = lib.run_designs(eq, B)
    k = 250 - 2
    stat = {}
    for nm in ("zM", "z5", "zNW5"):
        v = st[nm][:, 0, k]
        stat[nm + "_median_at_250"] = None if not np.isfinite(np.median(v)) else round(float(np.median(v)), 3)
        stat[nm + "_share_undefined_at_250"] = round(float(np.mean(~np.isfinite(v))), 3)
    stat["lead_yearly_median_at_250"] = round(float(np.median(st["x"][:, 0, k]) * lib.SQ), 5)
    stat["limb5_share_at_250"] = round(float(np.mean(st["elig"][:, 0, k])), 3)
    for tau in lib.TAUS:
        lg = lib.msprt_log(st["z5"][:, 0, k], 249, st["s2"][:, 0, k], tau / lib.SQ)
        lg = np.where(st["z5"][:, 0, k] > 0, lg, -np.inf)
        stat[f"loglam_tau{tau}_median_at_250"] = round(float(np.median(lg)), 3) if np.isfinite(np.median(lg)) else None
    _, zz = C.fast_pass(eq, 2)
    stat["B0_dsr_z_median_at_250_N2"] = round(float(np.nanmedian(zz[:, 0, 249])), 3)
    out[case] = {"seed": seed, "inc_sharpe": S, "paths": P, "stats": stat,
                 "pass_by_250": {k2: round(float(np.mean(v[:, 0] <= 250)), 3) for k2, v in fr.items()},
                 "pass_by_1000": {k2: round(float(np.mean(v[:, 0] <= 1000)), 3) for k2, v in fr.items()}}
    print(case, stat, flush=True)
json.dump(out, open(os.path.join(lib.HERE, "res_gaming.json"), "w"), indent=1)
