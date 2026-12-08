import sys, json, os, tempfile, yaml
from datetime import date
from pathlib import Path
R="/home/user/fin-tech-experiment"
sys.path[:0]=[R, R+"/tests", R+"/scripts"]
from synth import weekdays, write_csv
from helpers import COSTS_PATH, relaxed_limits
from engine import grid
import export_curves as ec

t=Path(tempfile.mkdtemp())
dates=weekdays(date(2018,1,2),600)
closes=[100+(i%50)*0.3+i*0.02 for i in range(len(dates))]
write_csv(t/"spy.csv",dates,closes)
lim=relaxed_limits(); lim.pop("daily_loss_stop_usd"); lim["daily_loss_stop_pct"]=50
(t/"limits.yaml").write_text(yaml.safe_dump(lim))
def mkspec(dials):
    return {"symbols":["SPY"],"csv":str(t/"spy.csv"),"window":{"start":"2018-01-02","end":dates[-1].isoformat()},
        "strategies":[{"name":"buyhold"},{"name":"trend","months":[3]}],"dials":dials,
        "limits":str(t/"limits.yaml"),"costs":COSTS_PATH,"holdout_years":2}
(t/"results").mkdir()
ec.ROOT=t
for name,dials in (("a",{"max_position_pct":[25,100]}),("b",{"max_position_pct":[25,100],"cost_multiplier":[1,2]})):
    (t/f"{name}.yaml").write_text(yaml.safe_dump(mkspec(dials)))
    spec=grid.load_spec(str(t/f"{name}.yaml"),root=t)
    res=grid.run_grid(spec)
    (t/"results"/f"grid-{name}.json").write_text(json.dumps(res))
    out=ec.export([(name,str(t/f"{name}.yaml"))])
    print(name,"stored",len(res["results"]),"exported",len(out))
    rc=ec.main(["--out",str(t/f"o{name}.json"),f"{name}:{t}/{name}.yaml"])
    print(name,"rc",rc)
