import json, numpy as np
o = json.load(open("run1.json")); real = o["real"]
print(json.dumps(real, indent=1))
def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); a = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - a) / d, (c + a) / d
for name in ("grw", "shuffle"):
    r = o[name]; n = len(r)
    print("\n==", name, "n seeds", n)
    any_gate = sum(x["n_gate"] > 0 for x in r); best_gate = sum(x["best_gate"] for x in r)
    any_beat = sum(x["n_beat"] > 0 for x in r); best_beat = sum(x["best_beats"] for x in r)
    print("P(any combo passes gate)", any_gate / n, wilson(any_gate, n))
    print("P(best passes gate)", best_gate / n)
    print("P(any combo return>=SPY)", any_beat / n, wilson(any_beat, n))
    print("P(best-by-gate-then-return return>=SPY)", best_beat / n)
    nb = np.array([x["n_beat"] for x in r]); ng = np.array([x["n_gate"] for x in r])
    print("mean n combos beating SPY", nb.mean(), "median", np.median(nb), "mean n gate", ng.mean(), "max gate", ng.max())
    d = np.array([x["best_diff"] for x in r]); md = np.array([x["max_diff"] for x in r]); msh = np.array([x["max_sh_diff"] for x in r])
    print("best_diff (grid best) mean/median/p95", d.mean(), np.median(d), np.percentile(d, 95))
    print("max_diff over combos mean/median/p5/p95/max", md.mean(), np.median(md), np.percentile(md, 5), np.percentile(md, 95), md.max())
    print("max sharpe diff mean/p95", msh.mean(), np.percentile(msh, 95))
    print("P(max_diff >= real max_diff)", (md >= real["max_diff"]).mean(), "real", real["max_diff"])
    print("P(max_sh_diff >= real)", (msh >= real["max_sh_diff"]).mean(), real["max_sh_diff"])
    print("P(n_gate>= real n_gate)", (ng >= real["n_gate"]).mean(), real["n_gate"])
    # SPY-only: dd_ok count
    print("P(any dd_ok)", np.mean([x["n_dd_ok"] > 0 for x in r]), "gate pass with non-buyhold best", np.mean(["buyhold" not in x["best_rule"] for x in r if x["best_gate"]]) if best_gate else None)
    from collections import Counter
    print(Counter(x["best_rule"] for x in r if x["best_gate"]).most_common(5))
