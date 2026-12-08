import json, tempfile, pathlib, sys
sys.path.insert(0,"/home/user/fin-tech-experiment/scripts")
import build_dashboard as bd
def res(combo, ret, ddr=0.5, bret=0.10):
    return {"combo":combo,"metrics":{"total_return":ret,"cagr":ret/5,"max_drawdown":-0.1,"dd_ratio":ddr,
      "start_equity":2000,"end_equity":2000*(1+ret),"realised_pnl":100,"trades":3,"refusals":0,
      "benchmark_total_return":bret,"benchmark_max_drawdown":-0.2,"start":"2015-01-02","end":"2019-12-31"}}
rs=[res({"symbol":"QQQ","strategy":"buyhold"},0.05),                       # fails return gate
    res({"symbol":"QQQ","strategy":"buyhold","vol_target":0.15},0.40),     # passes
    res({"symbol":"QQQ","strategy":"trend","months":[12][0]},0.05),
    res({"symbol":"QQQ","strategy":"tsmom","months":12},0.30),
    res({"symbol":"QQQ","strategy":"regime","regimes":["bull"]},0.02),
    res({"symbol":"QQQ","strategy":"regime","regimes":["bear"]},0.03),
    res({"symbol":"QQQ","strategy":"trend_weekly","weeks":26},0.05),
    res({"symbol":"QQQ","strategy":"trend_weekly","weeks":26,"vol_target":0.15},0.5)]
d=pathlib.Path(tempfile.mkdtemp()); (d/"grid-9999.json").write_text(json.dumps({"results":rs}))
rows=bd.rows_for("9999",d)
for r in rows: print(r["sym"],r["s"],r["out"],r["ret"],bd.passes(r),"|",bd.label(r))
print(bd.headline(rows,0.24)[0])
keys=[(r["sym"],r["s"],r["out"],r["cm"]) for r in rows]
from collections import Counter
print({k:v for k,v in Counter(keys).items() if v>1})
