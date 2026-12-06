import sys, json
from pathlib import Path
W = Path('/tmp/claude-0/s/334031442525/scratchpad/audit/trials/work')
sys.path.insert(0, str(W))
import os; os.chdir(W)
from engine import grid
MAP = {"0003":"","0004":"b","0005":"c","0006":"d","0008":"e","0009":"f","0010":"g","0011":"h","0012":"i","0013":"j","0014":"k","0015":"l","0016":"m"}
out = {}
only = sys.argv[1:] 
for exp, suf in MAP.items():
    if only and exp not in only: continue
    spec = grid.load_spec(W/f"docs/checkins/2026-12-04{suf}-grid.yaml".replace("04-grid","04-grid"), root=W)
    spec["montecarlo"] = None
    stored = json.loads((W/f"results/grid-{exp}.json").read_text())["results"]
    caps=[]; orig=grid._weekly_curve
    def grab(curve,bcurve,ledger):
        caps.append(([p.date.isoformat() for p in curve],[p.equity for p in curve])); return []
    grid._weekly_curve=grab
    try: res = grid.run_grid(spec, keep_curves=True)["results"]
    finally: grid._weekly_curve=orig
    rows=[]
    for r,cp in zip(res,caps):
        m=next(s["metrics"] for s in stored if s["combo"]==r["combo"])
        ok = all(abs(r["metrics"][k]-m[k])<1e-9 for k in ("total_return","max_drawdown"))
        rows.append({"combo":r["combo"],"match":ok,"dates":cp[0],"eq":cp[1],"metrics":r["metrics"]})
    out[exp]=rows
    print(exp,len(rows),"match",sum(x["match"] for x in rows),flush=True)
    json.dump(out,open(f"curves_{'_'.join(only) or 'all'}.json","w"))
