import random, tempfile, pathlib
exec(open("t1.py").read().split("D=days(8)")[0])
from engine.broker import scale_costs
N=120; D=days(N)
syms=["SPY","QQQ","IWM","IEF"]
def mk(sym,rng):
    out=[];p=100.0
    for d in D:
        o=p*(1+rng.uniform(-.004,.004)); c=o*(1+rng.uniform(-.006,.006)); p=c
        out.append(Bar(sym,d,o,max(o,c),min(o,c),c,1e6,datetime(d.year,d.month,d.day,21,tzinfo=timezone.utc)))
    return out
worst=0
for seed in range(20):
    rng=random.Random(seed)
    feeds={s:mk(s,rng) for s in syms}
    class St:
        def __init__(s): s.r=random.Random(seed+1000)
        def target_weights(s,bars,ctx):
            if s.r.random()<0.3:
                k=s.r.choice(syms+[None]); w={x:0.0 for x in syms}
                if k: w[k]=1.0
                s.w=w
            return dict(getattr(s,"w",{x:0.0 for x in syms}))
    tmp=pathlib.Path(tempfile.mkdtemp()); led=Ledger(tmp/"l.jsonl")
    br=SimBroker(10000,limits,costs,led)
    curve=run_multi(St(),feeds,br,led,D[0],D[-1])
    # replay
    cash=10000.0; pos={}
    for r in led:
        if r["kind"]=="fill":
            p=r["payload"]; q=p["qty"]
            if p["side"]=="buy": cash-=q*p["price"]+p["fee"]; pos[p["symbol"]]=pos.get(p["symbol"],0)+q
            else: cash+=q*p["price"]-p["fee"]; pos[p["symbol"]]=pos.get(p["symbol"],0)-q
    last={s:feeds[s][-1].close for s in syms}
    eq=cash+sum(q*last[s] for s,q in pos.items())
    worst=max(worst,abs(eq-curve[-1].equity), abs(cash-br.cash()))
    nf=sum(1 for r in led if r["kind"]=="fill"); nr=sum(1 for r in led if r["kind"]=="refusal")
    mincash=br.cash()
    print(seed,nf,nr,round(eq,4),round(curve[-1].equity,4), "cash",round(br.cash(),2))
print("worst diff",worst)
