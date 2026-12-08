import sys, json, tempfile, importlib.util, math
from datetime import date, timedelta
from pathlib import Path
R="/home/user/fin-tech-experiment"
sys.path[:0]=[R, R+"/scripts"]
import loop_postmortem as pm
t=Path(tempfile.mkdtemp())
def fwd(n, rule, drop_day=None):
    ds=[(date(2026,12,1)+timedelta(days=i)).isoformat() for i in range(n)]
    bench=[[d, round(100*(1+0.001*i),2)] for i,d in enumerate(ds)]
    eq=[]
    e=1000.0
    for i,d in enumerate(ds):
        e*= (0.95 if i==drop_day else 1.001)
        eq.append([d, round(e,2)])
    return {"results":[{"rule":rule,"current":True,"curve":eq}],"benchmark_curve":bench,"last_date":ds[-1],"days":n,"benchmark":"SPY"}
A={"symbol":"QQQ","strategy":"buyhold"}
B={"symbol":"QQQ","strategy":"trend","months":10}
out=str(t/"pm.json")
def run(f):
    p=t/"f.json"; p.write_text(json.dumps(f)); assert pm.main(["--forward",str(p),"--out",out])==0
    return json.load(open(out))
d1=run(fwd(30,A,drop_day=25)); print("day1 new_worst",d1["since_last"]["new_worst_days"], d1["date"])
d1b=run(fwd(30,A,drop_day=25)); print("rerun same day new_worst",d1b["since_last"]["new_worst_days"],"prev",d1b["since_last"]["previous_date"])
d2=run(fwd(35,A,drop_day=25)); print("day2 new_worst",d2["since_last"]["new_worst_days"])
old=run(fwd(30,A,drop_day=25)); print("older forward overwrote newer: date",old["date"],"forward_days",old["forward_days"])
dB=run(fwd(36,B,drop_day=25)); print("other rule: previous rule label from prev compared:",dB["label"],dB["since_last"]["previous_date"],dB["since_last"]["new_worst_days"])
