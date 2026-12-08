import json, os, sys, io, contextlib, copy
sys.path.insert(0, os.path.dirname(__file__))
from common import *
sys.path.insert(0, "scripts")
import loop_postmortem as PM

def run(a):
    o, e = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
        rc = PM.main(a)
    return rc, o.getvalue().strip(), e.getvalue().strip()

ds = dates(60)
def fwd(n, cur_rule, dip_at=None):
    c = curve(ds[:n], 0.001, 0.003)
    if dip_at is not None and dip_at < n:
        for i in range(dip_at, n):
            c[i][1] = round(c[i][1] * 0.9, 4)
    return {"forward_start": ds[0], "last_date": ds[n-1], "days": n, "benchmark": "SPY",
            "benchmark_curve": curve(ds[:n], 0.0005, 0.007),
            "results": [{"rule": cur_rule, "current": True, "curve": c}]}

d = tmpdir(); out = os.path.join(d, "pm.json")
# run 1: fresh file, 60 sessions, a 10% drop at session 50
json.dump(fwd(60, CUR, dip_at=50), open(os.path.join(d, "f60.json"), "w"))
print("run1 fresh:", run(["--forward", os.path.join(d, "f60.json"), "--out", out]))
# run 2: a stale file from session 40 (daily-sim failed, older file read)
json.dump(fwd(40, CUR), open(os.path.join(d, "f40.json"), "w"))
print("run2 stale:", run(["--forward", os.path.join(d, "f40.json"), "--out", out]))
pm = json.load(open(out)); print("   file now dated", pm["date"], "episodes", len(pm["episodes"]), "since_last", pm["since_last"])
# run 3: fresh again: the same 10% episode is reported as new again
print("run3 fresh:", run(["--forward", os.path.join(d, "f60.json"), "--out", out]))
# run 4: rule changed: previous file is for QQQ; new rule SPY trend; since_last compares different rules
json.dump(fwd(60, CH), open(os.path.join(d, "f60b.json"), "w"))
print("run4 other rule:", run(["--forward", os.path.join(d, "f60b.json"), "--out", out]))
pm = json.load(open(out)); print("   since_last", pm["since_last"])
