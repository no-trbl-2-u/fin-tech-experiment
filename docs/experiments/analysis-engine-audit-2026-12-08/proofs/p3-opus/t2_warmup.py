import sys, tempfile
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *
# Same synthetic price path; one folder starts 2025-01-02 (the workflow's --start), one 2023-01-02.
# price_fn depends on date only, so overlapping days have identical prices.
def pf(i, d):
    k = (d - date(2023,1,2)).days
    c = 100 * (1.0006 ** k) * (1 + 0.01*math.sin(k*0.9))
    return c*(1-0.002), c
for start in (date(2025,1,1), date(2023,1,2)):
    tmp = tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p3-opus/work")
    days = weekdays(start, date(2026,12,8))
    write(tmp, "SPY", days, price_fn=pf); write(tmp, "QQQ", days, price_fn=pf)
    cands = [({"symbol":"QQQ","strategy":"tsmom","months":24}, False),
             ({"symbol":"QQQ","strategy":"trend","months":24}, False),
             ({"symbol":"QQQ","strategy":"trend_weekly","weeks":104}, False)]
    res = fs.simulate(cands, tmp, LIMITS, COSTS, now=now_after(date(2026,12,8)))
    print("bars from", start, [(r["label"], round(r["total_return"],5), r["fills"]) for r in res["results"]], "bench", round(res["results"][0]["benchmark_return"],5))
