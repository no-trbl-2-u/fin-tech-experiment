import json, os, sys, tempfile, io, contextlib
from datetime import date, timedelta
sys.path.insert(0, "/home/user/fin-tech-experiment/scripts")
import loop_postmortem as lp
D = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(__file__)))
days = [(date(2026, 12, 3) + timedelta(i)).isoformat() for i in range(6)]
bench = [[d, 2000 + i] for i, d in enumerate(days)]
A = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
B = {"symbol": "SPY", "strategy": "trend", "months": 10}
def fw(rule, vals, last):
    return {"results": [{"rule": rule, "current": True, "curve": [[d, v] for d, v in zip(days, vals)]}],
            "benchmark_curve": bench, "last_date": last, "days": len(days)}
def run(f):
    json.dump(f, open(f"{D}/fw.json", "w"))
    o = io.StringIO()
    with contextlib.redirect_stdout(o): rc = lp.main(["--forward", f"{D}/fw.json", "--out", f"{D}/pm.json"])
    return rc, o.getvalue().strip()
# Day 1: rule A, a 10% drop peaking 12-04
print("A day:", run(fw(A, [2000, 2100, 1890, 1900, 1950, 1960], "2026-12-08")))
# Rule changes to B: B has a 3% drop from the same peak date. Compared against A's file.
print("B day:", run(fw(B, [2000, 2100, 2037, 2040, 2050, 2060], "2026-12-09")))
pm = json.load(open(f"{D}/pm.json")); print("since_last:", pm["since_last"], "rule:", pm["label"])
# same-day re-run: today's news vanishes
os.remove(f"{D}/pm.json")
print("run1:", run(fw(A, [2000, 2100, 1890, 1900, 1950, 1960], "2026-12-08")))
print("run2 same day, same file:", run(fw(A, [2000, 2100, 1890, 1900, 1950, 1960], "2026-12-08")))
