import sys; R="/home/user/fin-tech-experiment"; sys.path.insert(0,R)
D="/tmp/claude-0/s/334031442525/scratchpad/audit/gate/data/"
from engine.grid import load_spec, run_grid
import json
spec=load_spec({"symbols":["QQQ"],"csv":{"QQQ":D+"qqq_daily.csv","IEF":D+"ief_daily.csv","SPY":D+"spy_daily.csv"},
 "benchmark":{"symbol":"SPY","csv":D+"spy_daily.csv"},"window":{"start":"2016-01-04","end":"2026-12-02"},
 "capital":2000,"limits":R+"/config/limits.yaml","costs":R+"/config/costs.yaml",
 "strategies":[{"name":"trend_weekly","weeks":[26],"out":"IEF"},{"name":"trend_weekly","weeks":[26]},{"name":"buyhold","vol_target":0.15}],
 "dials":{"cost_multiplier":[1]}})
r=run_grid(spec)
for x in r["results"]:
    m=x["metrics"];print(x["combo"],round(m["total_return"],4),round(m["max_drawdown"],4),m["gate_pass"],m["end"],x["fragile"],x["stressed"])
