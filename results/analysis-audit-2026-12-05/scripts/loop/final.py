import json, numpy as np, statistics
o = json.load(open("run1.json")); nd = statistics.NormalDist()
def wil(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); a = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** .5
    return round((c - a) / d, 3), round((c + a) / d, 3)
out = {}
edges = [-1, 0, 0.1, 0.25, 0.5, 1, 2, 100]
for k in ("grw", "shuffle"):
    r = o[k]; n = len(r)
    f = lambda key: sum(bool(x[key]) for x in r)
    out[k] = {"n": n, "any_gate": (f("best_gate"), wil(f("best_gate"), n)), "best_beats_spy_return": (f("best_beats"), wil(f("best_beats"), n)),
              "spy_only_any_gate": (sum(x["spy_n_gate"] > 0 for x in r), wil(sum(x["spy_n_gate"] > 0 for x in r), n)),
              "spy_only_any_beat": (sum(x["spy_n_beat"] > 0 for x in r), wil(sum(x["spy_n_beat"] > 0 for x in r), n)),
              "best_gate_and_2x": sum(x["best_gate"] and x["best_gate_2x"] for x in r)}
    d = np.array([x["best_diff"] for x in r]); out[k]["hist_best_diff"] = np.histogram(d, bins=edges)[0].tolist()
    out[k]["best_diff_median"] = float(np.median(d)); out[k]["best_diff_p95"] = float(np.percentile(d, 95))
print(json.dumps(out, indent=1)); print("edges", edges)
T = 8.9; sd = (1 / T) ** .5; g = 0.5772
for N in (6, 29, 144, 154):
    e = sd * ((1 - g) * nd.inv_cdf(1 - 1 / N) + g * nd.inv_cdf(1 - 1 / (N * np.e)))
    print("N", N, "E[max SR annual | true SR=0]", round(e, 3))
