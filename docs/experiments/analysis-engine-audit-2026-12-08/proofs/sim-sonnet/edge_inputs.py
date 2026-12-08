"""Table 4: edge inputs, driven through the REAL scripts.loop_decision.evidence / main and engine.overfit.dsr_of."""
import os as _os, sys as _sys, tempfile as _tf
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent)); _sys.path.insert(0, str(_P(__file__).resolve().parents[5]))
_os.chdir(_os.environ.get("SIM_OUT") or _tf.gettempdir())   # outputs go here, never into the checkout
import sys, json, os, tempfile, traceback
import numpy as np
pass  # repo root: see the lines above
from scripts import loop_decision as LD
from engine import overfit
from sim_core import *
from harness import *

OUT = {}
def lim(ev):
    return {k: (v["ok"], v["value"]) for k, v in ev["limbs"].items()}

# ---- A. few days of data: evidence() and dsr_of() on 1, 2, 5 curve points (and 3, 4 returns) --------------
rng = np.random.default_rng([SEED, 4001, 0])
R = gen(rng, 1, 400, [0.7, 2.0], 0.5)[0]            # a strong challenger
A = {}
for n in (1, 2, 3, 5, 6, 59, 60):
    try:
        fdoc = fdoc_for(R, n)
        ev = LD.evidence([], INC, cand_rule(0), fdoc, {"n": 168, "effective": 5})
        A[n] = {"passed": ev["passed"], "limbs": {k: [ok, v] for k, (ok, v) in lim(ev).items()}}
    except Exception as e:
        A[n] = {"EXCEPTION": repr(e)}
OUT["A_few_days_evidence"] = A
B = {}
for T in (0, 1, 2, 3, 4, 5, 10):
    r = list(R[:T, 1]); other = list(R[:T, 0])
    try:
        B[T] = {"dsr_of": overfit.dsr_of(r, [other, r], 168) if T else None}
    except Exception as e:
        B[T] = {"EXCEPTION": repr(e)}
OUT["A_dsr_of_by_returns"] = B

# ---- B. identical / near identical candidate, many paths, real evidence() at n = 60,120,252 --------------------
def passrate(make, n_list, paths, K, nt, seed_id, sr=0.7):
    out = {n: 0 for n in n_list}
    for p in range(paths):
        rng = np.random.default_rng([SEED, seed_id, p])
        base = gen(rng, 1, max(n_list) - 1, [sr], 0.0)[0]            # (T,1) incumbent
        cols = make(base[:, 0], rng, K)                                # (T,K+1)
        for n in n_list:
            fdoc = fdoc_for(cols, n)
            ok = any(LD.evidence([], INC, cand_rule(k), fdoc, {"n": nt, "effective": 1})["passed"] for k in range(K))
            out[n] += ok
    return {n: v / paths for n, v in out.items()}

def clones(eps, noise):
    def f(b, rng, K):
        cols = [b] + [b + eps + noise * SIGMA_D * rng.standard_normal(len(b)) for _ in range(K)]
        return np.stack(cols, 1)
    return f
NL = (60, 120, 252)
PATHS = 300
C = {}
C["identical (eps=0, noise=0), K=1, N=2"] = passrate(clones(0, 0), NL, PATHS, 1, 2, 4100)
C["eps=+1e-9/day, noise 0, K=1, N=2"] = passrate(clones(1e-9, 0), NL, PATHS, 1, 2, 4101)
C["eps=+1e-9/day, noise 0, K=1, N=168"] = passrate(clones(1e-9, 0), NL, PATHS, 1, 168, 4101)
C["noise 1e-4 sd, eps 0, K=1, N=2"] = passrate(clones(0, 1e-4), NL, PATHS, 1, 2, 4102)
C["5 near-clones noise 1e-4 sd, N=6 (coded)"] = passrate(clones(0, 1e-4), NL, PATHS, 5, 6, 4103)
C["5 near-clones noise 1e-4 sd, N=168"] = passrate(clones(0, 1e-4), NL, PATHS, 5, 168, 4103)
C["5 near-clones noise 1e-2 sd (=1% of daily vol), N=168"] = passrate(clones(0, 1e-2), NL, PATHS, 5, 168, 4104)
C["5 near-clones noise 0.3 sd, N=168"] = passrate(clones(0, 0.3), NL, PATHS, 5, 168, 4105)
C["5 independent-ish noise 1.0 sd (=1 daily vol: true no edge), N=168"] = passrate(clones(0, 1.0), NL, PATHS, 5, 168, 4106)
C["control: incumbent true Sharpe 0.0, 5 near-clones noise 1e-4, N=168"] = {}
rng0 = None
def passrate0(): 
    return passrate(clones(0, 1e-4), NL, PATHS, 5, 168, 4107, sr=0.0)
C["control: incumbent true Sharpe 0.0, 5 near-clones noise 1e-4, N=168"] = passrate0()
OUT["B_clones_pass_rate_at_n_sessions"] = {"note": f"paths={PATHS}; incumbent true Sharpe 0.7 unless named; pass = the REAL evidence bar passes for at least one candidate at that session", **C}

# ---- C. flat series --------------------------------------------------------------------------------------
ds = dates(100)
flat = [[d, 1.0] for d in ds]
rngf = np.random.default_rng([SEED, 4200, 0]); pos = gen(rngf, 1, 99, [0.7, 1.5], 0.5)[0]
def doc(results, shadow):
    return {"results": results, "benchmark_curve": [[d, 1.0] for d in ds], "shadow": {"curve": shadow}}
F = {}
cases = {
 "challenger flat, incumbent flat": ([{"rule": INC, "curve": flat, "fragile": False}, {"rule": cand_rule(0), "curve": flat, "fragile": False}], flat),
 "challenger flat, incumbent positive": ([{"rule": INC, "curve": curve_from_returns(ds, pos[:, 0]), "fragile": False}, {"rule": cand_rule(0), "curve": flat, "fragile": False}], curve_from_returns(ds, pos[:, 0])),
 "challenger positive, incumbent+shadow flat": ([{"rule": INC, "curve": flat, "fragile": False}, {"rule": cand_rule(0), "curve": curve_from_returns(ds, pos[:, 1]), "fragile": False}], flat),
 "challenger positive, only one rule in file (no incumbent entry)": ([{"rule": cand_rule(0), "curve": curve_from_returns(ds, pos[:, 1]), "fragile": False}], flat),
}
for name, (res, sh) in cases.items():
    try:
        ev = LD.evidence([], INC, cand_rule(0), doc(res, sh), {"n": 168, "effective": 5})
        F[name] = {"passed": ev["passed"], "limbs": {k: [ok, v] for k, (ok, v) in lim(ev).items()}}
    except Exception as e:
        F[name] = {"EXCEPTION": repr(e), "tb": traceback.format_exc().splitlines()[-3:]}
OUT["C_flat"] = F

# ---- D. main() end to end on files ------------------------------------------------------------------
import yaml, io, contextlib
tmp = tempfile.mkdtemp()
def run_main(n, R, nt_extra=0, name=""):
    d = os.path.join(tmp, name); os.makedirs(d, exist_ok=True)
    fd = fdoc_for(R, n); fd.update({"forward_start": dates(n)[0], "days": n, "last_date": dates(n)[-1], "costs_used": None})
    for r in fd["results"]:
        r["total_return"] = 0.0
    json.dump(fd, open(f"{d}/fwd.json", "w"))
    yaml.safe_dump({**INC, "set_on": "2030-01-01", "set_by": "claude", "reason": "x"}, open(f"{d}/before.yaml", "w"))
    yaml.safe_dump({**cand_rule(0), "set_on": "2030-01-01", "set_by": "claude", "reason": "x"}, open(f"{d}/after.yaml", "w"))
    err, o = io.StringIO(), io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(o):
        rc = LD.main(["--log", f"{d}/decisions.jsonl", "--date", dates(n)[-1], "--before", f"{d}/before.yaml",
                      "--after", f"{d}/after.yaml", "--reason", "sim", "--forward", f"{d}/fwd.json",
                      "--trials", f"{d}/trials.jsonl", "--results-dir", f"{d}/noresults"])
    return {"rc": rc, "stdout": o.getvalue().strip()[:300], "stderr": err.getvalue().strip()[:600]}
D = {}
for n in (1, 2, 5):
    D[f"main() with {n} curve points, strong challenger"] = run_main(n, R, name=f"n{n}")
D["main() with 120 points, strong challenger (true Sharpe 2.0 vs 0.7)"] = run_main(120, gen(np.random.default_rng([SEED, 4300, 0]), 1, 119, [0.7, 2.5], 0.5)[0], name="n120")
OUT["D_main_end_to_end"] = D
json.dump(OUT, open("table4.json", "w"), indent=1, default=str)
print(json.dumps(OUT, indent=1, default=str)[:9000])
