"""Monte Carlo through the real engine.overfit.dsr_of, as loop_decision.evidence calls it
(challenger among the spread). Others: K-1 rules, market-like, pairwise corr ~0.9, true ann Sharpe 0.7.
Challenger: true ann Sharpe A, corr with market rho_c. Pass = DSR >= 0.95. Also excluded variant,
and near-copies (corr 0.99) of (a) the rule in force (one of the others) (b) the challenger."""
import math, sys, numpy as np
from engine import overfit
def run(T, K, N, A, rho_c=0.5, copies=0, of=None, paths=300, seed=0):
    rng = np.random.default_rng(seed)
    vol = 0.01
    inc = exc = 0; dsr_i = []; dsr_e = []
    for _ in range(paths):
        m = rng.standard_normal(T)
        others = [math.sqrt(.9)*m + math.sqrt(.1)*rng.standard_normal(T) for _ in range(K-1)]
        others = [vol*(o + 0.7/math.sqrt(252)) for o in others]
        ch = vol*(rho_c*m + math.sqrt(1-rho_c**2)*rng.standard_normal(T) + A/math.sqrt(252))
        extra = []
        for _ in range(copies):
            base = others[0] if of == "incumbent" else ch
            extra.append(base + vol*0.1*rng.standard_normal(T))  # ~0.995 corr
        c = list(ch)
        tr = [c] + [list(o) for o in others] + [list(e) for e in extra]
        vi = overfit.dsr_of(c, tr, N + copies)
        ve = overfit.dsr_of(c, tr[1:], N + copies)
        dsr_i.append(vi or 0); dsr_e.append(ve or 0)
        inc += (vi or 0) >= .95; exc += (ve or 0) >= .95
    return inc/paths, exc/paths, float(np.median(dsr_i)), float(np.median(dsr_e))
print("pass rate incl / excl, median DSR incl / excl")
for T in (60, 252):
    for K in (8,):
        for N in (21, 168):
            for A in (0, 1, 2, 3, 6, 12, 30):
                r = run(T, K, N, A)
                print(f"T={T} K={K} N={N} A={A:>2}: pass {r[0]:.2f}/{r[1]:.2f}  median {r[2]:.3f}/{r[3]:.3f}")
print("near-copies, K=8, N=168")
for T in (60, 252):
    for A in (0, 1, 3, 6):
        base = run(T, 8, 168, A)
        ci = run(T, 8, 168, A, copies=6, of="incumbent")
        cc = run(T, 8, 168, A, copies=6, of="challenger")
        print(f"T={T} A={A}: none pass {base[0]:.2f} med {base[2]:.4f} | 6 copies of incumbent pass {ci[0]:.2f} med {ci[2]:.4f} | 6 copies of challenger pass {cc[0]:.2f} med {cc[2]:.4f}")
