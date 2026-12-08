"""Measure 7: textbook fixed-sample floor. One look at n returns, paired Sharpe-difference z-test one-sided at alpha/m, power 0.8:
 smallest detectable yearly lead  = sqrt(252) * (z_{1-alpha/m} + z_{0.8}) * sqrt((2 - 2 rho)/n).
(Variance of the daily difference of volatility-scaled returns, Jobson-Korkie 1981 / Memmel 2003 leading terms; the Sharpe^2 terms of Memmel's V are ignored.
Same as the sample-size formula n = (z_a + z_b)^2 V / delta^2 for a one-sided z-test on a mean.)"""
import json, math
from statistics import NormalDist
N = NormalDist()
rows = []
for n in (252, 504, 1260, 2520):
    for rho in (0.0, 0.5, 0.9, 0.99):
        for m in (1, 168):
            lead = math.sqrt(252) * (N.inv_cdf(1 - 0.05 / m) + N.inv_cdf(0.8)) * math.sqrt((2 - 2 * rho) / n)
            rows.append(dict(n=n, rho=rho, m=m, floor_lead_yearly=round(lead, 4)))
json.dump(rows, open("stage_floor.json", "w"), indent=1)
for r in rows: print(r)
