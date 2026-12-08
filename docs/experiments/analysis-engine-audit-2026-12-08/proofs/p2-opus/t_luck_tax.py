import math, statistics, sys, random
from datetime import date
from statistics import NormalDist
sys.path.insert(0, "scripts")
import loop_scorecard as sc
from t_basic import fwd, line, QQQ, WEEKLY, days

# luck: 70 days, hand-computed t, z, N
n = 70
r = random.Random(3)
bench = [2000.0]; rule = [2000.0]
for _ in range(n - 1):
    b = r.gauss(0.0003, 0.01); bench.append(round(bench[-1] * (1 + b), 2))
    rule.append(round(rule[-1] * (1 + b + r.gauss(0.004, 0.004)), 2))
f = fwd([(QQQ, rule), (WEEKLY, bench)], bench, current=0)
dec = [line("2026-12-04", WEEKLY, QQQ, n=160)]
L = sc.score(dec, f)["luck"]
leads = [rule[i] / rule[i - 1] - bench[i] / bench[i - 1] for i in range(1, n)]
m, s = statistics.mean(leads), statistics.stdev(leads)
t = m / (s / math.sqrt(len(leads)))
z = NormalDist().inv_cdf(1 - 0.05 / 320)
need = math.ceil(((z + NormalDist().inv_cdf(0.9)) * s / m) ** 2)
ds = days(n); span = (date.fromisoformat(ds[-1]) - date.fromisoformat(ds[0])).days
print("t", L["t_statistic"], round(t, 4), "z", L["critical_value"], round(z, 4))
print("verdict", L["verdict"], "days_needed", L["days_needed"], need, "months", L["months_needed"], max(1, math.ceil((need - 69) / 21)))
print("per year", L["forward_return_per_year"], round((rule[-1] / rule[0]) ** (365.25 / span) - 1, 6))

# stale forward file: decisions run on to 2027-01-20, forward stops 2026-12-10
f = fwd([(QQQ, rule[:6]), (WEEKLY, bench[:6])], bench[:6], current=0)
dec = [line("2026-12-04", WEEKLY, QQQ, n=160), line("2027-01-20", QQQ, QQQ, n=170, action="kept")]
card = sc.score(dec, f)
print("stale: last_date", card["forward"]["last_date"], "last decision 2027-01-20; keys mentioning stale:",
      [k for k in card["forward"] if "stale" in k or "age" in k], "| luck sentence:", card["luck"]["sentence"])

# after tax hand check
n = 3
f = fwd([(QQQ, [2000, 2100, 2200]), (WEEKLY, [2000, 1900, 2300])], [2000, 2010, 2020], current=0)
f["results"][0].update(realised_pnl=150.0, start_equity=2000.0, end_equity=2200.0)
f["results"][1].update(realised_pnl=-50.0, start_equity=2000.0, end_equity=2300.0)
f["benchmark_result"] = {"realised_pnl": 0.0, "start_equity": 2000.0, "end_equity": 2020.0}
t = sc.score([], f, tax=(0.3, None))["after_tax"]
print("tax", [(e["label"], e["return_before_tax"], e["return_after_tax"]) for e in t["entries"]], t["benchmark"])
print("expected QQQ", 0.1, round((2200 - 45) / 2000 - 1, 6), "weekly", 0.15, 0.15)
