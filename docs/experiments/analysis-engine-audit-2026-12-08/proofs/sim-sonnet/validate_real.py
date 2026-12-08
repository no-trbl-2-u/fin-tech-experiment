"""Check vectorised sim_core against the REAL scripts.loop_decision.evidence (and engine.overfit.dsr_of)
on synthetic paths: pass/fail of every limb-combination at many (path, session) points, and the exact first-pass
session on whole paths (every session 2..N)."""
import os as _os, sys as _sys, tempfile as _tf
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent)); _sys.path.insert(0, str(_P(__file__).resolve().parents[5]))
_os.chdir(_os.environ.get("SIM_OUT") or _tf.gettempdir())   # outputs go here, never into the checkout
import sys, json, math
import numpy as np
pass  # repo root: see the lines above
from scripts import loop_decision as LD
from engine import overfit
from sim_core import *
from sim_core import _first
from harness import *

out = {"seed": SEED, "cases": []}
tot = bad = 0
def one(name, cid, K, rho, srs, nt, P, N, stride):
    global tot, bad
    rng = np.random.default_rng([SEED, 9000 + cid, 0])
    R = gen(rng, P, N - 1, srs, rho)
    ok = per_candidate_pass(R, nt)                    # (P,T,K); T index i = session i+2
    cmp = disagree = npass = 0; maxdiff = 0.0; firstmatch = 0; firsttot = 0
    for p in range(P):
        # whole-path first pass for candidate 0 and for the best candidate, all sessions (stride 1) if stride==1
        for k in ([0] if K == 1 else [0, K - 1]):
            first_real = None
            ns = list(range(2, N + 1)) if stride == 1 else list(range(2, N + 1, stride)) + [59, 60, 61]
            for n in sorted(set(ns)):
                fdoc = make = fdoc_for(R[p], n)
                # make the candidate under test the 'after'
                ev = LD.evidence([], INC, cand_rule(k), fdoc, {"n": nt, "effective": 1})
                mine = bool(ok[p, n - 2, k])
                cmp += 1
                npass += int(ev['passed'])
                if ev["passed"] != mine:
                    disagree += 1
                if n >= 4 and ev["limbs"]["deflated_sharpe"]["value"] is not None:
                    # compare the DSR numeric value with sim_core's z -> cdf (only where i recompute it)
                    pass
                if ev["passed"] and first_real is None:
                    first_real = n
                    if stride == 1: break
            if stride == 1:
                firsttot += 1
                fm = _first(ok[p, :, k][None, :])[0]
                if (first_real is None and not np.isfinite(fm)) or first_real == fm:
                    firstmatch += 1
    tot += cmp; bad += disagree
    rec = {"name": name, "K": K, "rho": rho, "srs": srs, "n_trials": nt, "paths": P, "N": N, "stride": stride,
           "points_compared": cmp, "real_passes_in_points": npass, "disagreements": disagree, "first_pass_exact_match": f"{firstmatch}/{firsttot}"}
    print(rec, flush=True); out["cases"].append(rec)

# strongish edge so that passes happen early, plus null cases
one("null K1 rho.5 N2 whole paths", 1, 1, 0.5, [0.0, 0.0], 2, 12, 260, 1)
one("edge K1 rho.5 N2 whole paths", 2, 1, 0.5, [0.0, 2.0], 2, 12, 200, 1)
one("null-0.7 K1 rho.99 N2 whole paths", 3, 1, 0.99, [0.7, 0.7], 2, 12, 260, 1)
one("null-0.7 K5 rho.9 N168 strided", 4, 5, 0.9, [0.7] * 6, 168, 10, 300, 7)
one("edge K5 rho0 N6 strided", 5, 5, 0.0, [0.0, 0, 0, 0, 0, 2.5], 6, 10, 300, 7)
one("null K20 rho.5 N21 strided", 6, 20, 0.5, [0.0] * 21, 21, 3, 200, 9)
one("null-0.7 K1 rho.9 N168 whole paths, many paths", 7, 1, 0.9, [0.7, 0.7], 168, 40, 160, 1)
one("edge 1.0 vs 0.0 K1 rho.5 N2 whole", 8, 1, 0.5, [0.0, 1.0], 2, 40, 200, 1)
out["total_points"] = tot; out["total_disagree"] = bad
print("TOTAL points", tot, "disagreements", bad)

# numeric DSR equality: engine.overfit.dsr_of against the z -> cdf used in sim_core
rng = np.random.default_rng([SEED, 9999, 0])
R = gen(rng, 5, 300, [0.3, 0.5, 0.9], 0.5)
mx = 0
for p in range(5):
    for T in (59, 100, 299):
        trial = [list(R[p, :T, j]) for j in range(3)]
        v = overfit.dsr_of(trial[1], trial, 3)
        r = R[p, :T, :]
        s = r.mean(0) / r.std(0, ddof=1)
        m = r[:, 1] - r[:, 1].mean(); m2 = (m**2).mean(); sk = (m**3).mean() / m2**1.5; ku = (m**4).mean() / m2**2
        z = (s[1] - math.sqrt(np.var(s, ddof=1)) * emax_const(3)) * math.sqrt(T - 1) / math.sqrt(1 - sk * s[1] + (ku - 1) / 4 * s[1]**2)
        mx = max(mx, abs(v - ND.cdf(z)))
print("max |dsr_of - sim formula|", repr(mx)); out["max_abs_dsr_diff"] = mx
json.dump(out, open("validate_real.json", "w"), indent=1)
