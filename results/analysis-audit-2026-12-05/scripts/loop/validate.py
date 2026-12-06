import sys, tempfile, os, shutil
sys.path.insert(0, "/home/user/fin-tech-experiment"); sys.path.insert(0, "/tmp/claude-0/s/334031442525/scratchpad/audit/loop")
import numpy as np
from datetime import date
import fastsim as F
R = "/home/user/fin-tech-experiment"
# 1. real data (truncated at 2024-12-02 by loader) through fastsim
ds, so, sc = F.load_real(f"{R}/data/verified/spy_daily.csv")
dq, qo, qc = F.load_real(f"{R}/data/verified/qqq_daily.csv")
assert ds == dq and ds[-1] <= date(2024, 12, 2)
cal = F.Cal(ds)
rules = [("QQQ","tsmom",12,None),("QQQ","buyhold",None,0.15),("QQQ","trend_weekly",26,None),("SPY","trend",10,None),("SPY","trend_weekly",26,0.15),("QQQ","trend",6,None),("SPY","buyhold",None,0.15),("QQQ","tsmom",12,0.15)]
res = F.run_rules({"SPY":sc,"QQQ":qc},{"SPY":so,"QQQ":qo},cal,rules,sc)
# 2. engine on same truncated csv
from engine import grid
tmp = tempfile.mkdtemp(dir="/tmp/claude-0/s/334031442525/scratchpad/audit/loop")
import csv
def cut(src, dst):
    with open(src) as f, open(dst, "w", newline="") as g:
        r = csv.reader(f); w = csv.writer(g); h = next(r); w.writerow(h)
        for row in r:
            if date.fromisoformat(row[0]) <= date(2024,12,2): w.writerow(row)
cut(f"{R}/data/verified/spy_daily.csv", f"{tmp}/spy.csv"); cut(f"{R}/data/verified/qqq_daily.csv", f"{tmp}/qqq.csv")
spec = {"symbols":["QQQ","SPY"],"csv":{"QQQ":f"{tmp}/qqq.csv","SPY":f"{tmp}/spy.csv"},"benchmark":{"symbol":"SPY","csv":f"{tmp}/spy.csv"},
 "window":{"start":"2016-01-04","end":"2024-12-02"},"holdout_years":2,"limits":f"{R}/config/limits.yaml","costs":f"{R}/config/costs.yaml",
 "strategies":[{"name":"tsmom","months":[12]},{"name":"tsmom","months":[12],"vol_target":0.15},{"name":"buyhold","vol_target":0.15},{"name":"trend_weekly","weeks":[26]},{"name":"trend_weekly","weeks":[26],"vol_target":0.15},{"name":"trend","months":[6,10]},{"name":"buyhold"}]}
# holdout_years=2 with end 2024-12-02 would cut tuning to 2022-12-02; set end so tuning end = 2024-12-02
spec["window"]["end"]="2026-12-02"
sp = grid.load_spec(spec, root=R)
out = grid.run_grid(sp)
print("tuning_end", out["meta"]["tuning_end"])
eng = {}
for r in out["results"]:
    c = r["combo"]; m = r["metrics"]
    eng[(c["symbol"], c["strategy"], c.get("months", c.get("weeks")), c.get("vol_target"))] = m
print(f"{'rule':38s} {'eng_tr':>8s} {'fast_tr':>8s} {'eng_dd':>7s} {'fast_dd':>7s} gate_e gate_f")
for rule, m, eq in res:
    k = (rule[0], rule[1], rule[2], rule[3])
    e = eng.get(k)
    if e: print(f"{str(rule):38s} {e['total_return']:8.4f} {m['tr']:8.4f} {e['max_drawdown']:7.4f} {m['dd']:7.4f} {e['gate_pass']!s:6s} {m['gate']!s}")
shutil.rmtree(tmp)
