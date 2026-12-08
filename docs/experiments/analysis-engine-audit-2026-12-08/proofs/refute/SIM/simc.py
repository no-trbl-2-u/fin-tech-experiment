"""SIM-C checks through the real evidence(): (a) near-cash challenger beside a losing rule in force;
(b) a challenger that trails the rule in force by a lot but has a high Sharpe, before the first change
(limb 5 then compares with the rule in force, since shadow == rule in force); (c) fragile None passes limb 6."""
import numpy as np
from scripts.loop_decision import evidence

R0 = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
R1 = {"symbol": "SPY", "strategy": "buyhold"}
T = 120
dates = [f"2027-{i:05d}" for i in range(T + 1)]
rng = np.random.default_rng(7)


def curve(r):
    return [[d, float(e)] for d, e in zip(dates, 2000 * np.concatenate([[1], np.cumprod(1 + r)]))]


def run(r0, r1, frag=None, shadow=None, n=2):
    c0, c1 = curve(r0), curve(r1)
    doc = {"benchmark_curve": c0, "results": [{"rule": R0, "curve": c0, "fragile": None},
                                              {"rule": R1, "curve": c1, "fragile": frag}],
           "shadow": {"curve": shadow or c0}}
    ev = evidence([], R0, R1, doc, {"n": n, "effective": n})
    return ev["passed"], {k: (v["ok"], v["value"]) for k, v in ev["limbs"].items() if k in ("deflated_sharpe", "beats_shadow", "not_fragile")}


# (a) near cash: 4 cents a day on $2000 plus tiny noise; rule in force loses ~25%
r1 = 0.0002 + 0.00002 * rng.standard_normal(T)
r0 = -0.0024 + 0.01 * rng.standard_normal(T)
print("a near-cash", run(r0, r1), "rule in force total", round(float(np.prod(1 + r0) - 1), 3))
# (c) same, fragile True vs None vs False
print("c fragile True", run(r0, r1, frag=True)[0], "False", run(r0, r1, frag=False)[0])
# (d) second change: shadow is fixed day one; rule in force (after a change) enters limb 4 only as one Sharpe in the spread, and limb 5 not at all
shadow = curve(-0.001 + 0.01 * rng.standard_normal(T))
r0b = 0.003 + 0.01 * rng.standard_normal(T)   # strong rule in force
r1b = 0.0005 + 0.002 * rng.standard_normal(T)  # weaker in return
print("d vs weak shadow, strong rule in force", run(r0b, r1b, shadow=shadow),
      "in force total", round(float(np.prod(1 + r0b) - 1), 3), "chal total", round(float(np.prod(1 + r1b) - 1), 3))
r1c = 0.0003 + 0.0003 * rng.standard_normal(T)
c0, c1 = curve(r0b), curve(r1c)
doc = {"benchmark_curve": c0, "results": [{"rule": R0, "curve": c0, "fragile": None}, {"rule": R1, "curve": c1, "fragile": None}], "shadow": {"curve": shadow}}
ev = evidence([{"date": dates[50], "action": "changed"}], R0, R1, doc, {"n": 2, "effective": 2})
print("e second change, N=2:", ev["passed"], {k: (v["ok"], v["value"]) for k, v in ev["limbs"].items()}, "in force", round(float(np.prod(1+r0b)-1),3), "chal", round(float(np.prod(1+r1c)-1),3))
