"""How often is the CSCV logit exactly 0 (best in-sample lands on the OOS median), and how far does the
reported `pbo` (strict < 0) sit from the share with logit <= 0? Null data: no rule has skill."""
import numpy as np
from engine import overfit as of

for n in (3, 5, 4):
    a, b = [], []
    for seed in range(30):
        M = (np.random.default_rng(seed).standard_normal((n, 64)) * 0.01).tolist()
        r = of.pbo_of(M)
        a.append(r["pbo"]); b.append(r["pbo_le_median"])
    print(f"N={n} rules, 64 days, null: mean pbo(<0) {np.mean(a):.3f}  mean share(<=0) {np.mean(b):.3f}")
