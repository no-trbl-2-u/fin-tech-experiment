"""Check common.fast_pass against the real scripts/loop_decision.evidence(), day by day.

Configs mix fat tails, high correlation and an edge so the DSR and shadow limbs flip both ways.
Seed 20261208.
"""
import json
import math
import sys
import time

import numpy as np

from pathlib import Path as _P
import os as _os, tempfile as _tf
HERE = _P(__file__).resolve().parent
ROOT = HERE.parents[4]
OUTDIR = _os.environ.get("SIM_OUT") or _tf.gettempdir()      # outputs go here, never into the checkout
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402

SEED = 20261208
CONFIGS = [  # (M, sr list, rho, dist, N, T, paths)
    (3, [0.7, 0.7, 3.0], 0.9, "normal", 3, 260, 6),
    (6, [0.0] * 5 + [2.5], 0.5, "t", 168, 260, 6),
    (2, [0.7, 0.7], 0.99, "garch", 2, 300, 6),
    (6, [0.7] * 6, 0.99, "normal", 6, 260, 6),
]


def main():
    rng = np.random.default_rng(SEED)
    out = []
    t0 = time.time()
    for M, srs, rho, dist, N, T, P in CONFIGS:
        eq = C.gen_equity(rng, P, M, T, srs, rho, dist)
        fp, z = C.fast_pass(eq, N)
        days = C.sessions(T)
        mism, checked, passes, max_dz = 0, 0, 0, 0.0
        for p in range(P):
            for t in range(2, T + 1, 1 if T <= 300 else 2):
                for i in range(1, M):
                    ev = C.real_pass(eq[p], t, i, N, days)
                    real = ev["passed"]
                    fast = bool(fp[p, i - 1, t - 1])
                    checked += 1
                    passes += real
                    v = ev["limbs"]["deflated_sharpe"]["value"]
                    if v is not None and not math.isnan(z[p, i - 1, t - 1]):
                        mine = C.ND.cdf(z[p, i - 1, t - 1])
                        max_dz = max(max_dz, abs(round(mine, 4) - v))
                    if real != fast:
                        mism += 1
                        if mism <= 3:
                            print("MISMATCH", M, rho, dist, p, t, i, real, fast,
                                  {k: x["ok"] for k, x in ev["limbs"].items()}, v)
        rec = {"M": M, "sr": srs, "rho": rho, "dist": dist, "N": N, "T": T, "paths": P,
               "checks": checked, "real_passes": passes, "mismatches": mism, "max_abs_dsr_diff_4dp": max_dz}
        print(rec, f"{time.time() - t0:.0f}s")
        out.append(rec)
    json.dump({"seed": SEED, "configs": out}, open(_os.path.join(OUTDIR, "validate.json"), "w"),
              indent=1)


if __name__ == "__main__":
    main()
