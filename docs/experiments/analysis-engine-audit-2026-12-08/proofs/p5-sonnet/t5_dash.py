import sys, json, shutil, os
sys.path.insert(0, "scripts"); sys.path.insert(0, ".")
from common import *
shutil.rmtree(W, ignore_errors=True); os.makedirs(W+"/res"); os.makedirs(W+"/exp")
import build_dashboard as bd
def res(combo, ret=0.5, bret=0.4, dd=0.1, bdd=0.3, cvr=0.5, cash_interest=None, rp=100.0, end_eq=3000.0, se=2000.0, start="2016-01-04", end="2024-12-02"):
    m = {"total_return":ret,"cagr":0.06,"max_drawdown":dd,"benchmark_total_return":bret,"benchmark_cagr":0.05,"benchmark_max_drawdown":bdd,
         "start_equity":se,"end_equity":end_eq,"dd_ratio":dd/bdd,"realised_pnl":rp,"trades":3,"refusals":0,"start":start,"end":end,
         "cvar_ratio":cvr,"cvar_ok":cvr<=.75}
    if cash_interest is not None: m["cash_interest"]=cash_interest
    return {"combo":combo,"metrics":m}
def write(exp, results):
    json.dump({"meta":{},"results":results}, open(f"{W}/res/grid-{exp}.json","w"))
    open(f"{W}/exp/{exp}-x.md","w").write(f"# e\n\n- id: {exp}\n- status: counts (note)\n")
# 1 labels: tsmom / regime / vol_target
write("0001", [
 res({"symbol":"QQQ","strategy":"buyhold","cost_multiplier":1}),
 res({"symbol":"QQQ","strategy":"buyhold","vol_target":0.15,"cost_multiplier":1}, ret=0.9),
 res({"symbol":"QQQ","strategy":"tsmom","months":6,"cost_multiplier":1}),
 res({"symbol":"QQQ","strategy":"trend","months":6,"cost_multiplier":1}, ret=0.2),
 res({"symbol":"QQQ","strategy":"regime","regimes":["calm"],"cost_multiplier":1}),
 res({"symbol":"QQQ","strategy":"buyhold","max_position_pct":50,"cost_multiplier":1}, ret=0.3),
])
rows = bd.rows_for("0001", W+"/res")
for r in rows: print(r["sym"], r["s"], r["out"], r["cm"], "ret", r["ret"], "|", bd.label(r))
keys = [(r["sym"],r["s"],r["out"],r["cm"]) for r in rows]
print("distinct row keys", len(set(keys)), "of", len(rows))
print("headline:", bd.headline(rows, 0.24)[0])
# 2 after tax with cash interest: stored after_tax includes interest tax; dashboard ignores
from engine.metrics import after_tax_return
se, ee, rp, ci = 2000.0, 2600.0, 100.0, 80.0
stored = after_tax_return(se, ee, rp+ci, 0.24)
write("0002", [res({"symbol":"SPY","strategy":"buyhold","cost_multiplier":1}, end_eq=ee, rp=rp, se=se, cash_interest=ci)])
r = bd.rows_for("0002", W+"/res")[0]
print("after tax: grid(taxes interest) %.5f dashboard %.5f" % (stored, bd.after_tax(r, 0.24)))
# 3 ddr rounding
write("0003", [res({"symbol":"SPY","strategy":"trend","months":6,"cost_multiplier":1}, dd=0.22501, bdd=0.3)])  # true ratio .750033
r = bd.rows_for("0003", W+"/res")[0]; print("ddr true", 0.22501/0.3, "stored", r["ddr"], "passes", bd.passes(r))
# cvr rounding
write("0004", [res({"symbol":"SPY","strategy":"trend","months":6,"cost_multiplier":1}, cvr=0.75004)])
r = bd.rows_for("0004", W+"/res")[0]; print("cvr true .75004 stored", r["cvr"], "passes", bd.passes(r))
# ret vs bret ties
write("0005", [res({"symbol":"SPY","strategy":"trend","months":6,"cost_multiplier":1}, ret=0.100001, bret=0.100004)])
r = bd.rows_for("0005", W+"/res")[0]; print("ret .100001 < bret .100004 passes?", bd.passes(r))
# 4 statuses
open(f"{W}/exp/0006-a.md","w").write("# e\n\n- Status: counts\n")
open(f"{W}/exp/0007-a.md","w").write("# e\n\n- **status:** counts\n")
open(f"{W}/exp/0008-a.md","w").write("# e\n\n- status: `shakedown`\n")
print("statuses", bd.statuses(["0006","0007","0008"], W+"/exp"))
# 5 mixed experiments: key collision
write("0010", [res({"symbol":"SPY","strategy":"trend","months":6,"cost_multiplier":1}, ret=0.9)])
write("0011", [res({"symbol":"SPY","strategy":"trend","months":6,"cost_multiplier":1}, ret=0.2)])
rows = bd.rows_for("0010", W+"/res")+bd.rows_for("0011", W+"/res")
print("headline over both:", bd.headline(rows,0.24)[0], "| page Map keeps last:", rows[-1]["exp"], rows[-1]["ret"])
# 6 results past tuning end accepted
write("0012", [res({"symbol":"SPY","strategy":"trend","months":6,"cost_multiplier":1}, end="2026-12-02")])
rows = bd.rows_for("0012", W+"/res"); print("row with end 2026-12-02 accepted:", rows[0]["end"], "| lead years", (min(r['start'] for r in rows)[:4], max(r['end'] for r in rows)[:4]))
# 7 ddr None
write("0013", [dict(res({"symbol":"SPY","strategy":"trend","months":6,"cost_multiplier":1}), metrics={**res({"symbol":"SPY","strategy":"trend","months":6,"cost_multiplier":1})["metrics"],"dd_ratio":None})])
try: bd.rows_for("0013", W+"/res")
except Exception as e: print("dd_ratio None ->", type(e).__name__)
