import json, tempfile, os, datetime as dt
from engine import trials, loop_log, holdout, paper_rules, idea
tmp=tempfile.mkdtemp()
p=os.path.join(tmp,"t.jsonl")
W=("2016-01-04","2024-12-02")
def L(src,rule,w=W,run="r1",**k): return trials.line(src,rule,w,run=run,recorded="2026-12-08",**k)
base={"symbol":"QQQ","strategy":"buyhold","vol_target":0.15,"cost_multiplier":1}
# A: spelling in identity
a=L("grid",base); b=L("grid",{**base,"cost_multiplier":1.0}); c=L("grid",{**base,"vol_target":0.150})
d=L("grid",{**base,"vol_target":15e-2})
print("A1 key equal 1 vs 1.0:",a["key"]==b["key"],"identity equal:",trials.identity(a)==trials.identity(b))
w=trials.append(p,[a,b]); print("A1 written",len(w),"expected 1")
e=L("grid",{**base,"cost_multiplier":2}); print("A2 cm2 same key",e["key"]==a["key"])
# vol_target int vs float
f=L("grid",{**base,"vol_target":1}); g=L("grid",{**base,"vol_target":1.0})
print("A3 vt 1 vs 1.0 key",f["key"]==g["key"],"identity",trials.identity(f)==trials.identity(g))
# B: same rule, different window end, run None (backtest)
x=L("backtest",{"symbol":"QQQ","strategy":"buyhold"},("2016-01-04","2020-01-01"),run=None)
y=L("backtest",{"symbol":"QQQ","strategy":"buyhold"},("2016-01-04","2024-12-02"),run=None)
print("B identity equal (different end):",trials.identity(x)==trials.identity(y))
# C: grid same run different end
x=L("grid",base,("2016-01-04","2020-01-01")); y=L("grid",base,("2016-01-04","2024-12-02"))
print("C identity equal:",trials.identity(x)==trials.identity(y))
# D: meta keys in rule
m=L("forward",{"symbol":"QQQ","strategy":"buyhold","reason":"a"},("2026-12-03","2026-12-07"),run=None)
n=L("forward",{"symbol":"QQQ","strategy":"buyhold","reason":"b"},("2026-12-03","2026-12-07"),run=None)
print("D keys:",m["key"],"|",n["key"], "equal",m["key"]==n["key"])
# E: key fallback spellings
q1=L("grid",{"symbol":"QQQ","strategy":"trend","months":30,"vol_target":1}); q2=L("grid",{"symbol":"QQQ","strategy":"trend","months":30,"vol_target":1.0})
print("E fallback key",q1["key"],q2["key"],q1["key"]==q2["key"])
# F: out key / unknown strategy typo in grid combos
t=L("grid",{"symbol":"QQQ","strategy":"buyhld"}); print("F typo strategy accepted, key:",t["key"])
t2=L("grid",{"symbol":"QQQ","strategy":"trend","month":6}); print("F2 typo key 'month':",t2["key"])
# G: window in holdout accepted
h=L("grid",base,("2016-01-04","2026-01-01"),returns=[["2025-01-0%d"%i,0.01] for i in range(1,9)])
print("G accepted holdout window/returns:",True)
