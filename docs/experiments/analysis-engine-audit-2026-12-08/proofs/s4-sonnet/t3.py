import json, os, tempfile, yaml, datetime as dt, random
from engine import trials, loop_log, paper_rules, idea, governor, provenance
tmp=tempfile.mkdtemp()
def ld(txt):
    p=os.path.join(tmp,"r.yaml"); open(p,"w").write(txt); 
    try: r=paper_rules.load(p); return "OK "+str(r)
    except Exception as e: return "ERR "+type(e).__name__+": "+str(e)
base="symbol: QQQ\nstrategy: trend\nset_on: 2026-12-04\nreason: x\n"
for name,t in {"month typo":base+"month: 6\n","dup key":base+"months: 6\nmonths: 7\n","vt str":base+"vol_target: '0.15'\n","vt .nan":base+"vol_target: .nan\n","months 10.0":base+"months: 10.0\n","empty":"","weeks on trend":base+"weeks: 5\n","strategy case":base.replace("trend","Trend"),"set_on str":base.replace("2026-12-04","'2026-12-04'"),"set_on datetime":base.replace("2026-12-04","2026-12-04 10:00:00"),"unicode sym":base.replace("QQQ","ＴＱＱＱ"),"vt 0.0000001":base+"vol_target: 0.0000001\n", "buyhold months":base.replace("trend","buyhold")+"months: 3\n"}.items():
    print("RULES",name,"->",ld(t))
# rule_key normalization
rk=loop_log.rule_key
print("rk",rk({"symbol":"QQQ","strategy":"trend"})==rk({"symbol":"QQQ","strategy":"trend","months":10}), rk({"symbol":"QQQ","strategy":"buyhold","vol_target":0.15})==rk({"symbol":"QQQ","strategy":"buyhold","vol_target":0.150,"months":3}))
print("rk 0.15 vs 0.155",rk({"symbol":"QQQ","strategy":"buyhold","vol_target":0.15}),rk({"symbol":"QQQ","strategy":"buyhold","vol_target":0.155}))
print("rk 0.1 vs 0.1000004",rk({"symbol":"QQQ","strategy":"buyhold","vol_target":0.1})==rk({"symbol":"QQQ","strategy":"buyhold","vol_target":0.1000004}))
# unicode in idea symbol / blocked
print("blocked",sorted(governor.ALWAYS_BLOCKED)[:8])
sym=sorted(governor.ALWAYS_BLOCKED)[0]
fw=sym.translate({ord(c):ord(c)+0xFEE0 for c in sym})
good={"date":"2026-12-07","title":"t","strategy_name":"range_filter","rule":"r","evidence":"n 1","source":None,"test":"t","test_window_end":"2024-12-02","symbols":[fw]}
try: idea.check(dict(good)); print("IDEA fullwidth blocked symbol",fw,"ACCEPTED")
except Exception as e: print("IDEA",e)
good["symbols"]=["QQQ"]; good["test_window_end"]="2024-12-03"
try: idea.check(dict(good))
except Exception as e: print("IDEA twe",e)
for tw in ["2024-12-02"]:
    good["test_window_end"]=tw; idea.check(dict(good)); print("idea ok at",tw)
for s in ["hold out set","h0ldout","hold-out","HOLD_OUT","sealed file","the sealed set","data/sealed"]:
    d=dict(good); d["rule"]=s
    try: idea.check(d); print("IDEA screen passes:",s)
    except Exception as e: print("IDEA screen blocks:",s)
# counts / clusters
random.seed(1)
def mk(vals): 
    d0=dt.date(2025,1,1); return [[(d0+dt.timedelta(i)).isoformat(),v] for i,v in enumerate(vals)]
a=[random.gauss(0,.01) for _ in range(60)]
b=[x*2 for x in a]; c=[random.gauss(0,.01) for _ in range(60)]
mkl=lambda sym,r: trials.line("grid",{"symbol":sym,"strategy":"buyhold"},("2016-01-04","2024-12-02"),run="r",returns=mk(r),recorded="2026-12-08")
print("counts a,b,c",trials.counts([mkl("AAA",a),mkl("BBB",b),mkl("CCC",c)]),"expected distinct 3 effective 2")
# forward line with returns refreshed? identity dedup keeps first series
f1=trials.line("forward",{"symbol":"QQQ","strategy":"buyhold"},("2026-12-03","2026-12-04"),returns=mk(a[:5]),recorded="2026-12-05")
f2=trials.line("forward",{"symbol":"QQQ","strategy":"buyhold"},("2026-12-03","2026-12-08"),returns=mk(a[:25]),recorded="2026-12-08")
p=os.path.join(tmp,"t.jsonl"); trials.append(p,[f1]); w=trials.append(p,[f2])
print("forward refreshed? written:",len(w),"stored series len",len(trials.read(p)[0]["returns"]),"(grown day has 25)")
print("identity equal (grown forward)",trials.identity(f1)==trials.identity(f2))
# effective: forward short series (<20) with no overlap => separate cluster although same as grid rule? same key -> rep longest
