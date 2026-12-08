"""Size of each boundary on independent N(0,1) increments (pure null), z_n = S_n/sqrt(n) at every n = 59..H-1."""
import sys, json, time, math
import numpy as np
import bdlib as B
rng = np.random.default_rng(424242)
out = []
for H in (252, 504):
    for m, npaths in ((1, 400000), (5, 400000), (20, 800000), (168, 3000000)):
        c = B.bound(m, H)
        hit = 0; done = 0; t0 = time.time()
        chunk = 20000
        while done < npaths:
            x = rng.standard_normal((chunk, H - 1))
            S = np.cumsum(x, 1)
            n = np.arange(1, H)
            z = S[:, 58:] / np.sqrt(n[58:])
            hit += int((z > c).any(1).sum()); done += chunk
        p = hit / done; a = 0.05 / m
        row = dict(design="B2 boundary", H=H, m=m, alpha=a, paths=done, rate=p, se=math.sqrt(a * (1 - a) / done), ratio=p / a, sec=round(time.time() - t0))
        print(row, flush=True); out.append(row)
# B4 trivial single-look and B1 daily looks (no boundary) for the record
json.dump(out, open("size_check.json", "w"), indent=1)
