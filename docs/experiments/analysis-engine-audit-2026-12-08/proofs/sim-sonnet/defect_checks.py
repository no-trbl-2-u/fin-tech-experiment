"""dwell vs change_budget at the boundary, and what 'sessions' counts, using the REAL scripts.loop_decision.evidence."""
import os as _os, sys as _sys, tempfile as _tf
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent)); _sys.path.insert(0, str(_P(__file__).resolve().parents[5]))
_os.chdir(_os.environ.get("SIM_OUT") or _tf.gettempdir())   # outputs go here, never into the checkout
import sys; pass  # repo root: see the lines above
import numpy as np
from scripts import loop_decision as LD
from sim_core import *; from harness import *
rng = np.random.default_rng([SEED, 5000, 0]); R = gen(rng, 1, 200, [0.0, 3.0], 0.5)[0]
c = 99                                    # a change logged on the 100th session's date
for n in (115, 118, 119, 120, 121, 122):
    fd = fdoc_for(R, n); ds = dates(n)
    ex = [{"date": ds[c], "action": "changed"}]
    ev = LD.evidence(ex, INC, cand_rule(0), fd, {"n": 2, "effective": 2})
    print("n", n, "sessions since change", n - 1 - c, "dwell", ev["limbs"]["dwell"]["ok"], ev["limbs"]["dwell"]["value"],
          "budget", ev["limbs"]["change_budget"]["ok"], ev["limbs"]["change_budget"]["value"])
# 59 returns pass the '60 sessions' limb
fd = fdoc_for(R, 60); ev = LD.evidence([], INC, cand_rule(0), fd, {"n": 2, "effective": 2})
print("curve points 60 -> returns used by DSR 59; challenger_sessions ok:", ev["limbs"]["challenger_sessions"]["ok"])
