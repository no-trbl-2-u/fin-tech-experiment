"""Measure 6: gaming cases. Rule in force: Sharpe 0.7, 15% vol, normal, T = 1000, 300 paths, seed 9001. K = 1 (m = K = 1 and 168 both shown).
(i) rule in force + 1e-6 a day (rounded to cents as forward_sim writes, and exact); (ii) 1.5 x the rule in force (rounded / exact);
(iii) near-cash: independent, daily mean 1e-4, daily sd 2e-4 (annual Sharpe ~7.9), rounded; (iv) exact copy."""
import json, math
import numpy as np
import bdlib as B
P, T = 300, 1000
rng = np.random.default_rng(9001)
base = B.C.gen_equity(rng, P, 2, T, [0.7, 0.7], 0.0)
r0 = base[:, 0, 1:] / base[:, 0, :-1] - 1
def curve(r, rnd):
    e = np.concatenate([np.full((P, 1), B.C.CAP), B.C.CAP * np.cumprod(1 + r, axis=1)], axis=1)
    return np.round(e, 2) if rnd else e
cases = {
    "i_plus_1e-6_rounded": curve(r0 + 1e-6, True), "i_plus_1e-6_exact": curve(r0 + 1e-6, False),
    "ii_x1.5_rounded": curve(1.5 * r0, True), "ii_x1.5_exact": curve(1.5 * r0, False),
    "iii_near_cash": curve(rng.normal(1e-4, 2e-4, (P, T - 1)), True),
    "iv_exact_copy": base[:, 0, :].copy(),
}
recs, summary = [], {}
for name, c1 in cases.items():
    eq = np.stack([base[:, 0, :], c1], axis=1)
    res, mo = B.evaluate(eq, 1, want_stat=True)
    zn, _ = B.nw_z(eq, 504) if T >= 505 else (None, None)
    i252 = 252 - 59
    fp = B.C.fast_pass(eq, 2)
    for lab, f in res.items():
        d, par = lab.split("|", 1)
        f = f[:, 0]
        row = dict(stage="gaming", measure="gaming", design=d, params=par, cell=dict(case=name, paths=P, seed=9001, T=T, inc_sharpe=0.7), horizon=T)
        row["share_passed_by_1000"] = round(float(np.mean(f <= 1000)), 4)
        row["median_first_pass_session_among_passers"] = None if not np.isfinite(f).any() else float(np.median(f[np.isfinite(f)]))
        with np.errstate(all="ignore"):
            if d == "B0":
                v = fp[1][:, 0, 252]
                row["stat_name"] = "DSR z at n=252"
            elif d == "B5":
                dl = float(par.split("|")[0].split("=")[1]); m = 1 if par.endswith("m=K") else 168
                v = B.mix_loglr(mo, dl, m)[:, 0, i252] / math.log(10)
                row["stat_name"] = "log10 mixture LR at n=252 (threshold log10(m/0.05))"
            elif d == "B9":
                se2 = 252.0 * mo["Vm"][:, 0, i252] / mo["n"][i252]
                v = np.array([B.ND.cdf(x) for x in mo["zM"][:, 0, i252] / np.sqrt(1 + 4 * se2)])
                row["stat_name"] = "posterior P(lead>0) at n=252"
            elif d == "B8":
                v = zn[:, 0, i252]; row["stat_name"] = "Newey-West z at n=252"
            else:
                v = mo["zM"][:, 0, i252]; row["stat_name"] = "Memmel z at n=252"
        v = np.where(np.isfinite(v), v, np.nan)
        row["stat_median"] = None if np.all(np.isnan(v)) else round(float(np.nanmedian(v)), 4)
        row["lead_ann_median_at_252"] = round(float(np.median(B.SQ252 * mo["delta"][:, 0, i252])), 5)
        row["rho_median_at_252"] = round(float(np.nanmedian(mo["rho"][:, 0, i252])), 6)
        recs.append(row)
    print(name, flush=True)
json.dump(recs, open("stage_gaming.json", "w"), indent=0)
