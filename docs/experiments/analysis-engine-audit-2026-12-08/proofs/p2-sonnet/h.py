import sys, json, random, math
sys.path.insert(0,'.'); sys.path.insert(0,'scripts')
import loop_scorecard as ls
from datetime import date, timedelta
def days(n, start=date(2026,12,3)):
    out=[];d=start
    while len(out)<n:
        if d.weekday()<5: out.append(d.isoformat())
        d+=timedelta(1)
    return out
def curve(ds, rets, start=2000.0):
    e=start; out=[]
    for d,r in zip(ds,rets):
        e*= (1+r); out.append([d,e])
    return out
BS={"symbol":"SPY","feed":"iex","adjustment":"all","dividends":True}
def fwd(n, rules, brets, div=True):
    ds=days(n)
    f={"forward_start":ds[0] if ds else "2026-12-03","last_date":ds[-1] if ds else None,"days":n,"benchmark":"SPY",
       "benchmark_curve":curve(ds,brets),
       "results":[{"rule":r,"label":"x","current":c,"curve":curve(ds,rr)} for r,c,rr in rules]}
    if div:
        f["benchmark_series"]=BS; f["series"]={"SPY":BS,"QQQ":dict(BS,symbol="QQQ")}
    return f
R1={"symbol":"QQQ","strategy":"buyhold"}
R2={"symbol":"QQQ","strategy":"trend","months":10}
def dec(date_, act, b, a, att, fd=0):
    return {"date":date_,"action":act,"rule_before":b,"rule_after":a,"reason":"r","forward_days":fd,"attempt_count":att}
