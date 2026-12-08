"""Table 2b: power with a realistic forward file: 1 incumbent + 7 candidates (8 rules). Only candidate 1 has a true edge
(Sharpe cand), the other 6 candidates and the incumbent share the incumbent's true Sharpe. rho 0.5 across all.
The 'any' policy: change when any candidate passes. Also reports how often the passing candidate is a no-edge one is
NOT tracked here; see first-pass 'edge' vs 'any' split below (policy 'edge only' = candidate 1 passes)."""
import os as _os, sys as _sys, tempfile as _tf
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent)); _sys.path.insert(0, str(_P(__file__).resolve().parents[5]))
_os.chdir(_os.environ.get("SIM_OUT") or _tf.gettempdir())   # outputs go here, never into the checkout
import json
import numpy as np
from sim_core import *
P, T, K = int(_os.environ.get("SIM_PATHS", 4000)), 999, 7
res = []; cid = 0
for (sc, si) in [(1.0, 0.0), (1.0, 0.7), (2.0, 0.0), (2.0, 0.7)]:
    cid += 1
    srs = [si, sc] + [si] * (K - 1)
    acc = {}
    for c in range(P // 250):
        rng = np.random.default_rng([SEED, 800 + cid, c])
        R = gen(rng, 250, T, srs, 0.5)
        for nt in (K + 1, 168):
            ok = per_candidate_pass(R, nt)
            a = acc.setdefault(nt, {"any": [], "edge": [], "other": []})
            from sim_core import _first
            a["any"].append(_first(ok.any(2))); a["edge"].append(_first(ok[:, :, 0])); a["other"].append(_first(ok[:, :, 1:].any(2)))
    for nt, a in acc.items():
        row = {"sharpe_candidate_with_edge": sc, "sharpe_incumbent_and_other_rules": si, "n_trials": nt, "rules_in_file": K + 1,
               "paths": P, "cell_id": 800 + cid}
        for k, v in a.items():
            fp = np.concatenate(v)
            row[k] = {"p_by": {str(h): float(np.mean(fp <= h)) for h in (60, 250, 500, 1000)}, "t50": quantile_day(fp, .5), "t80": quantile_day(fp, .8)}
        res.append(row); print(row, flush=True)
json.dump(res, open("table2b.json", "w"), indent=1)
