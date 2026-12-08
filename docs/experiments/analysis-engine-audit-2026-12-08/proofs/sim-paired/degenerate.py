"""SIM-E style degenerate inputs through spec 21's paired test (plain Python, check.py's py_paired). Seed 20261208.
PYTHONPATH=. python docs/experiments/analysis-engine-audit-2026-12-08/proofs/sim-paired/degenerate.py -> degenerate.json beside this file."""
import json, os, sys, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import importlib.util
src = open(os.path.join(HERE, "check.py")).read().split("# 1-3:")[0]
ns = {"__file__": os.path.join(HERE, "check.py")}; exec(compile(src, "check_head", "exec"), ns)
py_paired = ns["py_paired"]
rng = np.random.default_rng(20261208)
out = {}
for n in (60, 250):
    r = list(rng.normal(0.7 / 252, 0.15 / math.sqrt(252), n))
    for name, ch in (("plus_1e-9_a_day", [x + 1e-9 for x in r]), ("plus_1e-6_a_day", [x + 1e-6 for x in r]),
                     ("minus_1e-6_a_day", [x - 1e-6 for x in r]),
                     ("noise_1e-4", [x + 1e-4 * e for x, e in zip(r, rng.standard_normal(n))]),
                     ("1.5x", [1.5 * x for x in r]),
                     ("cent_rounded_curve_plus_1e-6", None)):
        if ch is None:
            eq_i = np.round(2000 * np.cumprod(np.r_[1, 1 + np.array(r)]), 2)
            eq_c = np.round(2000 * np.cumprod(np.r_[1, 1 + np.array(r) + 1e-6]), 2)
            ri, rc = list(eq_i[1:] / eq_i[:-1] - 1), list(eq_c[1:] / eq_c[:-1] - 1)
            res = py_paired(rc, ri, 168)
        else:
            res = py_paired(ch, r, 168)
        out[f"n={n}|{name}|m=168"] = res
json.dump(out, open(os.path.join(HERE, "degenerate.json"), "w"), indent=1, default=str)
for k, v in out.items(): print(k, v)
