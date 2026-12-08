"""Table 7: the fixed-sample floor. One look at n returns, one-sided level alpha/m, power 0.8.
Smallest daily Sharpe lead delta solving  delta = (z_{1-alpha/m} + z_{0.8}) * sqrt(V / n),
V = 2(1 - rho) + 0.5 (a^2 + b^2 - 2 a b rho^2), a = b + delta  (Jobson and Korkie 1981, corrected by
Memmel 2003; the standard one-sided normal sample-size formula). Yearly lead = delta * sqrt(252).
python floor.py -> floor.json
"""
import json
import math
import os
from statistics import NormalDist

ND = NormalDist()
HERE = os.path.dirname(os.path.abspath(__file__))


def floor_lead(n, rho, m, inc_yearly=0.0, power=0.8, alpha=0.05):
    za, zb = ND.inv_cdf(1 - alpha / m), ND.inv_cdf(power)
    b = inc_yearly / math.sqrt(252)
    d = 0.0
    for _ in range(200):
        a = b + d
        V = 2 * (1 - rho) + 0.5 * (a * a + b * b - 2 * a * b * rho * rho)
        d = (za + zb) * math.sqrt(V / n)
    return d * math.sqrt(252)


if __name__ == "__main__":
    out = {}
    for inc in (0.0, 0.7):
        for n in (126, 252, 504, 1260, 2520):
            for rho in (0.0, 0.5, 0.9, 0.99):
                for m in (1, 168):
                    out[f"inc={inc}|n={n}|rho={rho}|m={m}"] = round(floor_lead(n - 1, rho, m, inc), 4)   # n sessions = n - 1 returns
    json.dump(out, open(os.path.join(HERE, "floor.json"), "w"), indent=1)
    print(out)
