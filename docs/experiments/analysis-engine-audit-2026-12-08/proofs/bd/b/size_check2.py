"""Size of the statistics themselves (limb 5 switched off): K=1, correlation 0.5, both rules Sharpe 0, 40,000 paths, T=1000 (curve points),
m = 1, daily looks from session 60. Shows what each design would reject with no edge and no help from limb 5."""
import json, math, numpy as np, bdlib as B
rng = np.random.default_rng(31337)
paths, batch = 40000, 1000
cnt = {}
done = 0
while done < paths:
    eq = B.C.gen_equity(rng, batch, 2, 1000, [0.0, 0.0], 0.5)
    mo = B.moments(eq); zM = mo["zM"]
    def add(k, ok): cnt[k] = cnt.get(k, 0) + int(ok.any(2).sum())
    add("B1 daily z>1.645 through 1000", zM > B.zc(0.05))
    add("B4 one look at 252", zM[:, :, 252 - 60:252 - 59] > B.zc(0.05))
    for H in (252, 504):
        add(f"B2 H={H}", zM[:, :, :H - 59] > B.bound(1, H))
    zn, _ = B.nw_z(eq, 504); add("B8 NW5 H=504", zn > B.bound(1, 504))
    for dl in (0.5, 1.0):
        add(f"B5 lead={dl} through 1000", B.mix_loglr(mo, dl, 1) >= math.log(20))
    se2 = 252.0 * mo["Vm"] / mo["n"]
    for q in (0.95, 0.99):
        add(f"B9 post>={q} through 1000", zM >= B.zc(1 - q) * np.sqrt(1 + 4 * se2))
    done += batch
out = {k: dict(rate=round(v / paths, 4), se=round(math.sqrt(v / paths * (1 - v / paths) / paths), 4)) for k, v in cnt.items()}
json.dump(dict(paths=paths, rates=out), open("size_check2.json", "w"), indent=1)
for k, v in out.items(): print(k, v)
