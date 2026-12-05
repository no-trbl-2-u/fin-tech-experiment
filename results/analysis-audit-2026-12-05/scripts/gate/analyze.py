import json, numpy as np
from datetime import date
C=json.load(open("curves.json"))
rng=np.random.default_rng(20261205)
def mdd(v):
    v=np.asarray(v,float); p=np.maximum.accumulate(v); return float(np.max((p-v)/p))
def dd_series(v):
    v=np.asarray(v,float); p=np.maximum.accumulate(v); return (p-v)/p
def longest_dd(v):
    d=dd_series(v); best=cur=0
    for x in d:
        cur=cur+1 if x>0 else 0; best=max(best,cur)
    return best
def metrics(v,dates):
    v=np.asarray(v,float); r=v[1:]/v[:-1]-1
    days=(date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days
    cagr=(v[-1]/v[0])**(365.25/days)-1
    k=int(np.floor(0.05*len(r))); cv=-np.sort(r)[:k].mean()
    d=dd_series(v); ulcer=float(np.sqrt(np.mean((100*d)**2)))
    m21=v[21:]/v[:-21]-1; 
    # calendar month worst
    ym=[x[:7] for x in dates]; last={}
    for i,y in enumerate(ym): last[y]=i
    idx=sorted(last.values()); mv=v[idx]; mr=mv[1:]/mv[:-1]-1
    return dict(total=float(v[-1]/v[0]-1),cagr=float(cagr),mdd=mdd(v),cvar95=float(cv),ulcer=ulcer,worst21d=float(m21.min()),worst_cal_month=float(mr.min()),
                longest_dd_days=int(longest_dd(v)),calmar=float(cagr/mdd(v)),vol=float(r.std(ddof=1)*np.sqrt(252)),sharpe0=float(r.mean()/r.std(ddof=1)*np.sqrt(252)))
def stat_boot(n,mean_block,rng):
    # Politis-Romano stationary bootstrap indices
    p=1.0/mean_block; idx=np.empty(n,int); idx[0]=rng.integers(n)
    new=rng.random(n)<p; st=rng.integers(0,n,n)
    for i in range(1,n): idx[i]=st[i] if new[i] else (idx[i-1]+1)%n
    return idx
def gate(rs,rb):
    cs=np.cumprod(1+rs); cb=np.cumprod(1+rb)
    ms=max(0,np.max(1-cs/np.maximum.accumulate(np.r_[1,cs])[1:])) ; mb=np.max(1-cb/np.maximum.accumulate(np.r_[1,cb])[1:])
    return cs[-1]-cb[-1], ms/mb, (cs[-1]>=cb[-1]) and (ms<=0.75*mb), cs[-1]-1, cb[-1]-1
out={"rules":{}}
for o in C:
    s=np.array(o["s"]); b=np.array(o["b"]); dates=o["dates"]
    rs=s[1:]/s[:-1]-1; rb=b[1:]/b[:-1]-1; n=len(rs)
    res={"window":[dates[0],dates[-1]],"n_days":n}
    res["strat"]=metrics(s,dates); res["spy"]=metrics(b,dates)
    res["gate"]=dict(ret_diff=float(s[-1]/s[0]-b[-1]/b[0]),dd_ratio=mdd(s)/mdd(b),pass_=bool(s[-1]/s[0]>=b[-1]/b[0] and mdd(s)<=0.75*mdd(b)))
    # bootstrap
    B=2000; blk=20; rd=np.empty(B); rr=np.empty(B); gp=np.empty(B,bool); retok=np.empty(B,bool); ddok=np.empty(B,bool)
    for k in range(B):
        ix=stat_boot(n,blk,rng); d,rt,g,_,_=gate(rs[ix],rb[ix]); rd[k]=d; rr[k]=rt; gp[k]=g
        cs=np.cumprod(1+rs[ix]);cb=np.cumprod(1+rb[ix]); retok[k]=cs[-1]>=cb[-1]; ddok[k]=rt<=0.75
    q=lambda x:[float(np.percentile(x,5)),float(np.percentile(x,50)),float(np.percentile(x,95))]
    res["boot"]=dict(ret_diff_p5_50_95=q(rd),dd_ratio_p5_50_95=q(rr),p_gate=float(gp.mean()),p_ret_ok=float(retok.mean()),p_dd_ok=float(ddok.mean()),reps=B,block=blk)
    # which metrics strategy wins on (lower-better except calmar,total,cagr)
    S,Y=res["strat"],res["spy"]
    res["wins"]={k:bool(S[k]<Y[k]) for k in("mdd","cvar95","ulcer","worst21d","worst_cal_month","longest_dd_days")}
    res["wins"]["worst21d"]=bool(S["worst21d"]>Y["worst21d"]); res["wins"]["worst_cal_month"]=bool(S["worst_cal_month"]>Y["worst_cal_month"])
    res["wins"]["calmar"]=bool(S["calmar"]>Y["calmar"]); res["wins"]["cagr"]=bool(S["cagr"]>Y["cagr"])
    # subperiods
    subs={}
    yrs=sorted({d[:4] for d in dates})
    def sub(a,bn):
        ii=[i for i,d in enumerate(dates) if a<=d<=bn]
        if len(ii)<20: return None
        ss=s[ii];bb=b[ii]; ms,mb=mdd(ss),mdd(bb); 
        return dict(n=len(ii),ret_s=float(ss[-1]/ss[0]-1),ret_b=float(bb[-1]/bb[0]-1),dd_s=ms,dd_b=mb,ratio=float(ms/mb) if mb>0 else None,
                    ret_ok=bool(ss[-1]/ss[0]>=bb[-1]/bb[0]),dd_ok=bool(mb>0 and ms<=0.75*mb))
    for y in yrs: subs[y]=sub(y+"-01-01",y+"-12-31")
    regimes={"1987crash":("1987-08-01","1987-12-31"),"dotcom2000-02":("2000-03-01","2002-12-31"),"gfc2007-09":("2007-10-01","2009-06-30"),"2018Q4":("2018-09-01","2018-12-31"),"covid2020":("2020-02-01","2020-06-30"),"2022":("2022-01-01","2022-12-31"),"1990s":("1990-01-01","1999-12-31"),"2010s":("2010-01-01","2019-12-31"),"2016-19":("2016-01-01","2019-12-31"),"2020-24":("2020-01-01","2024-12-02")}
    reg={k:sub(*v) for k,v in regimes.items()}
    res["years"]={k:v for k,v in subs.items() if v}
    res["regimes"]={k:v for k,v in reg.items() if v}
    # leave-one-year-out gate
    loyo={}
    for y in yrs:
        keep=np.array([d[:4]!=y for d in dates[1:]])
        if keep.sum()<250: continue
        d,rt,g,_,_=gate(rs[keep],rb[keep]); loyo[y]=dict(ret_diff=float(d),ratio=float(rt),pass_=bool(g))
    res["loyo"]=loyo; res["loyo_pass_frac"]=float(np.mean([v["pass_"] for v in loyo.values()]))
    # rolling 3y windows (start monthly)
    roll=[];i=0
    while i+756<len(s):
        ss=s[i:i+757];bb=b[i:i+757]; roll.append((dates[i],bool(ss[-1]/ss[0]>=bb[-1]/bb[0]),bool(mdd(ss)<=0.75*mdd(bb)))); i+=21
    res["roll3y"]=dict(n=len(roll),pass_gate=float(np.mean([a and c for _,a,c in roll])),ret_ok=float(np.mean([a for _,a,_ in roll])),dd_ok=float(np.mean([c for _,_,c in roll])))
    out["rules"][o["name"]]=res
json.dump(out,open("analysis.json","w"),indent=1)
for k,r in out["rules"].items():
    print("\n==",k,r["window"]); print(" gate",r["gate"]); print(" boot",r["boot"]); print(" wins",r["wins"])
    for who in("strat","spy"): print(" ",who,{a:round(b,4) for a,b in r[who].items()})
    print(" loyo pass frac",r["loyo_pass_frac"],"roll3y",r["roll3y"])
    print(" regimes",{a:(round(v["ret_s"],2),round(v["ret_b"],2),round(v["ratio"],2) if v["ratio"] else None,v["ret_ok"],v["dd_ok"]) for a,v in r["regimes"].items()})
