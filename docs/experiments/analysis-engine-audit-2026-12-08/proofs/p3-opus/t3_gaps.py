import sys, tempfile, traceback
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *
days = weekdays(date(2025,1,2), date(2026,12,8))
# (a) candidate symbol missing one forward session bar (e.g. no IEX print that day)
tmp = tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p3-opus/work")
write(tmp, "SPY", days); write(tmp, "QQQ", days); write(tmp, "IEF", [d for d in days if d != date(2026,12,7)])
cands = [({"symbol":"QQQ","strategy":"buyhold"}, True), ({"symbol":"IEF","strategy":"buyhold"}, False)]
try:
    fs.simulate(cands, tmp, LIMITS, COSTS, now=now_after(date(2026,12,8))); print("a: ran")
except Exception as e:
    print("a: whole simulation raised", type(e).__name__, e)
# (b) run on the first forward day only (days == 1)
tmp2 = tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p3-opus/work")
d1 = [d for d in days if d <= date(2026,12,3)]
write(tmp2, "SPY", d1); write(tmp2, "QQQ", d1)
try:
    r = fs.simulate([({"symbol":"QQQ","strategy":"buyhold"}, True)], tmp2, LIMITS, COSTS, now=now_after(date(2026,12,3))); print("b: ran", r["days"])
except Exception as e:
    print("b: whole simulation raised", type(e).__name__, e)
# (c) SPY (benchmark) itself missing a forward session: rules still aligned?
tmp3 = tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p3-opus/work")
write(tmp3, "SPY", [d for d in days if d != date(2026,12,7)]); write(tmp3, "QQQ", days)
try:
    r = fs.simulate([({"symbol":"QQQ","strategy":"buyhold"}, True)], tmp3, LIMITS, COSTS, now=now_after(date(2026,12,8))); print("c: ran", r["days"])
except Exception as e:
    print("c: whole simulation raised", type(e).__name__, e)
