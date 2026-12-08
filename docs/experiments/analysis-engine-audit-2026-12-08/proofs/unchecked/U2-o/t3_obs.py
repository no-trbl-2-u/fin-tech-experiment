import sys, math, json, tempfile
sys.path.insert(0, "/home/user/fin-tech-experiment/scripts")
from datetime import date, timedelta
from pathlib import Path
import fetch_option_bars as f
from engine.fetch import Row
hol = {date(2023,11,23), date(2023,12,25), date(2024,1,1), date(2024,1,15)}
d=f.SPY_START; sess=[]
while d <= date(2024,1,31):
    if d.weekday()<5 and d not in hol: sess.append(d)
    d+=timedelta(days=1)
out=Path(tempfile.mkdtemp())
spy=[Row(x,400+math.sin(i),401+math.sin(i),399+math.sin(i),400+math.sin(i),1e6) for i,x in enumerate(sess)]
f._write_rows(spy, out/"spy_raw_daily.csv")
e=f.expiries()[0]; s,t=f.window(e); sym=f.occ_symbol("SPY",e,"C",400.0)
rows=[Row(x,5,5.5,4.5,5,10) for x in sess if s<=x<=t]
f._write_rows(rows, out/f"{sym}.csv")
json.dump({"contracts":[{"symbol":sym,"expiry":e.isoformat(),"start":s.isoformat(),"end":t.isoformat()}]}, open(out/"meta.json","w"))
print("contract days", len(rows))
print("observations windows=(20,):", len(f.observations(out, None, (20,))))
print("observations FIT_WINDOWS:", len(f.observations(out, None, f.FIT_WINDOWS)))
