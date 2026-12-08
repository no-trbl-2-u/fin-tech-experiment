import itertools, random
from engine import generator as gen, paper_rules, loop_log, trials
from engine.regime import REGIMES

def eff(r):
    r = gen.trading(r)
    s = r["strategy"]
    e = [r["symbol"], s]
    if s=="trend": e.append(r.get("months",10))
    if s=="tsmom": e.append(r.get("months",12))
    if s=="trend_weekly": e.append(r.get("weeks",40))
    if s=="regime": e.append(tuple(sorted(r["regimes"])))
    e.append(float(r["vol_target"]) if "vol_target" in r else None)
    return tuple(e)

leaders=[]
for sym in ("SPY","QQQ","IWM"):
    for vt in (None,0.05,0.1,0.15,0.04,0.07,1.98,2,2.0,1,0.0001):
        base={"symbol":sym}
        v={} if vt is None else {"vol_target":vt}
        leaders.append({**base,"strategy":"buyhold",**v})
        for m in (None,1,2,10,12,13,22,24):
            mm={} if m is None else {"months":m}
            leaders.append({**base,"strategy":"trend",**mm,**v})
            leaders.append({**base,"strategy":"tsmom",**mm,**v})
        for w in (None,1,4,5,14,40,100,104):
            ww={} if w is None else {"weeks":w}
            leaders.append({**base,"strategy":"trend_weekly",**ww,**v})
        for n in range(1,4):
            for rs in itertools.combinations(REGIMES,n):
                leaders.append({**base,"strategy":"regime","regimes":list(rs),**v})
print(len(leaders),"leaders")
bad=0; seen_global={}
for L in leaders:
    try: P=gen.proposals(L)
    except Exception as e:
        print("ERR",L,e); bad+=1; continue
    effs=[eff(p) for p in P]; keys=[gen.key(p) for p in P]
    for p in P:
        paper_rules.check({**p,"set_on":__import__("datetime").date.min,"reason":"-"})
    if len(set(effs))!=len(effs) or len(set(keys))!=len(keys) or eff(L) in effs or gen.key(L) in keys:
        print("DUP",L); bad+=1
    for p,e,k in zip(P,effs,keys):
        if seen_global.setdefault(k,e)!=e:
            print("KEY COLLISION",k,seen_global[k],e); bad+=1
        # trials key equal?
        if trials.distinct_key(p)!=k: print("keymismatch"); bad+=1
    # key->eff reverse
for k1 in list(seen_global):
    pass
inv={}
for k,e in seen_global.items(): inv.setdefault(e,set()).add(k)
for e,ks in inv.items():
    if len(ks)>1: print("TWO KEYS",e,ks); bad+=1
print("bad",bad)
# spelling checks
a={"symbol":"SPY","strategy":"trend"}; b={"symbol":"SPY","strategy":"trend","months":10}; c={"symbol":"SPY","strategy":"trend","months":10,"weeks":5}
print(gen.key(a),gen.key(b),gen.key(c))
print(gen.key({"symbol":"SPY","strategy":"regime","regimes":["up-calm","down-calm"]})==gen.key({"symbol":"SPY","strategy":"regime","regimes":["down-calm","up-calm"]}))
# near-equal vol targets
x=gen.key({"symbol":"SPY","strategy":"buyhold","vol_target":0.1500004}); y=gen.key({"symbol":"SPY","strategy":"buyhold","vol_target":0.15})
print("vol 0.1500004 vs 0.15 same key:",x==y, x, y)
x=gen.key({"symbol":"SPY","strategy":"buyhold","vol_target":1.234561}); y=gen.key({"symbol":"SPY","strategy":"buyhold","vol_target":1.234564})
print("1.234561 vs 1.234564 same key:",x==y,x,y)
