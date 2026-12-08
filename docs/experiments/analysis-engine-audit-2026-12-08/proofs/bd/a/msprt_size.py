"""B5 size check: iid N(0, s2) daily differences with known variance; P(the one-sided mixture ratio reaches
1/alpha at any look n = 59..2519 returns). Seed 77. python msprt_size.py -> msprt_size.json"""
import json, math, os
import numpy as np
import lib
rng = np.random.default_rng(77)
out = {}
n = np.arange(1, 2520, dtype=float)
for s2 in (2.0, 0.2, 0.02):
    for tau in lib.TAUS:
        for m in (1, 20):
            hit = tot = 0
            for _ in range(10):
                W = np.cumsum(rng.standard_normal((10000, 2519)), axis=1)
                z = W / np.sqrt(n)
                lg = lib.msprt_log(z, n, s2, tau / lib.SQ)
                ok = (z > 0) & (lg >= math.log(m / 0.05))
                hit += int(ok[:, 58:].any(axis=1).sum()); tot += 10000
            out[f"s2={s2}|tau={tau}|m={m}"] = {"alpha": 0.05 / m, "size": hit / tot, "paths": tot}
            print(s2, tau, m, hit / tot, flush=True)
json.dump(out, open(os.path.join(lib.HERE, "msprt_size.json"), "w"), indent=1)
