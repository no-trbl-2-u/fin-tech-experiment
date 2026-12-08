"""B0 under a growing registry: the fast version equals the slow one built from common.fast_pass calls."""
import json, os, time
import numpy as np
import eng
M, T = 16, 400
avail = np.array([1] * 6 + [20 * (j - 5) for j in range(6, M)])
rng = np.random.default_rng(4242)
eq = eng.C.gen_equity(rng, 50, M, T, [0.7] * M, 0.9)
out = {}
for nm, Nf, pre in (("ii", lambda t: int((avail <= t).sum()), None), ("iii", lambda t: 168, None), ("b", lambda t: 6, 6)):
    s = eng.b0_growing(eq, avail, Nf, pre)
    f = eng.b0_growing_fast(eq, avail, Nf, pre)
    zs, zf = s[1], f[1]
    fin = np.isfinite(zs) | np.isfinite(zf)
    out[nm] = {"ok_agree": float(np.mean(s[0] == f[0])), "ok_true": int(s[0].sum()),
               "z_max_gap": float(np.max(np.abs(np.where(fin, zs - zf, 0))))}
    print(nm, out[nm])
json.dump(out, open(os.path.join(eng.HERE, "check_b0.json"), "w"), indent=1)
