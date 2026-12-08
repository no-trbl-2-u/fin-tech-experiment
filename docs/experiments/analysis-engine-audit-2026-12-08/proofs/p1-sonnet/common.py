import json, random, os, sys, tempfile, datetime as dt
import yaml
ROOT="."
sys.path.insert(0, ROOT); sys.path.insert(0, ROOT+"/scripts")
import loop_decision as LD
from engine import loop_log

def sessions(n, start=dt.date(2026,12,3)):
    out=[]; d=start
    while len(out)<n:
        if d.weekday()<5: out.append(d.isoformat())
        d+=dt.timedelta(days=1)
    return out

def curve(days, mu, sd, seed):
    r=random.Random(seed); e=2000.0; out=[[days[0], round(e,2)]]
    for d in days[1:]:
        e*=1+r.gauss(mu,sd); out.append([d, round(e,2)])
    return out

RULES=[{"symbol":"QQQ","strategy":"buyhold","vol_target":0.15},
       {"symbol":"QQQ","strategy":"trend_weekly","weeks":26},
       {"symbol":"QQQ","strategy":"trend","months":8},
       {"symbol":"SPY","strategy":"buyhold"},
       {"symbol":"QQQ","strategy":"tsmom","months":6},
       {"symbol":"QQQ","strategy":"buyhold"}]

def fwd(n=70, challenger_mu=0.004, fragile=False, shadow_mu=0.0, frag_key=True, fragile_val=None):
    days=sessions(n)
    res=[]
    for i,r in enumerate(RULES):
        mu = challenger_mu if i==1 else 0.0005*(i%3)
        e={"rule":r,"label":"x","current": i==0,"curve":curve(days,mu,0.003 if i==1 else 0.01,100+i)}
        if frag_key: e["fragile"]= fragile if i==1 else False
        if fragile_val is not None and i==1: e["fragile"]=fragile_val
        res.append(e)
    return {"forward_start":days[0],"last_date":days[-1],"days":n,"benchmark":"SPY",
            "benchmark_curve":curve(days,0.0003,0.01,7),"results":res,
            "shadow":{"rule":RULES[0],"status":"ran","curve":curve(days,shadow_mu,0.01,55)}}

def counted(n=150, eff=20): return {"n":n,"effective":eff,"distinct":50}
