import sys, os, json, tempfile, shutil, hashlib
from datetime import date, timedelta
from pathlib import Path
sys.path.insert(0,"/home/user/fin-tech-experiment/scripts"); sys.path.insert(0,"/home/user/fin-tech-experiment")
import loop_generate as lg
from engine import trials, generator as gen
import yaml

def write_csv(path, start=date(2023,1,2), end=date(2024,12,2), seed=0.001):
    d,px,rows,i=start,100.0,["date,open,high,low,close,volume"],0
    while d<=end:
        if d.weekday()<5:
            i+=1; px*=1+seed+(0.012 if i%3==0 else -0.004)+(0.02 if i%50==0 else 0)
            rows.append(f"{d.isoformat()},{px:.4f},{px*1.01:.4f},{px*.99:.4f},{px:.4f},1000")
        d+=timedelta(days=1)
    Path(path).write_text("\n".join(rows)+"\n")
def box():
    t=Path(tempfile.mkdtemp())
    (t/"log").mkdir(); write_csv(t/"spy.csv"); write_csv(t/"qqq.csv",seed=0.0015)
    (t/"candidates.yaml").write_text("- {symbol: SPY, strategy: buyhold}\n- {symbol: QQQ, strategy: buyhold}\n")
    (t/"rules.yaml").write_text("symbol: QQQ\nstrategy: buyhold\nvol_target: 0.15\nset_on: 2026-12-04\nset_by: claude\nreason: x\n")
    return t
def args(t,day,trials_=True,**kw):
    a=["--rules",str(t/"rules.yaml"),"--candidates",str(t/"candidates.yaml"),"--generated",str(t/"generated.yaml"),"--archive",str(t/"ga.yaml"),"--log",str(t/"log"/"generated.jsonl"),"--date",day,"--start","2023-06-01","--csv",f"SPY={t/'spy.csv'}","--csv",f"QQQ={t/'qqq.csv'}","--cash-rate","none"]
    if trials_: a+=["--trials",str(t/"log"/"trials.jsonl")]
    return a
def ls(t):
    return {p.name:hashlib.sha1(p.read_bytes()).hexdigest()[:8] for p in sorted(t.rglob("*")) if p.is_file() and p.suffix in(".yaml",".jsonl") and p.name not in("candidates.yaml","rules.yaml")}

# 1 determinism
t1,t2=box(),box()
r1=lg.main(args(t1,"2026-12-07")); r2=lg.main(args(t2,"2026-12-07"))
print("rc",r1,r2,"identical outputs:",
  all((t1/f).read_bytes().replace(str(t1).encode(),b"X")==(t2/f).read_bytes().replace(str(t2).encode(),b"X") for f in ("generated.yaml","log/generated.jsonl","log/trials.jsonl")))
tr=trials.read(t1/"log"/"trials.jsonl"); gl=[json.loads(l) for l in (t1/"log"/"generated.jsonl").read_text().splitlines()]
print("registry lines",len(tr),"kept",len(gl))
print("registry keys unique:",len({x['key'] for x in tr})==len(tr))
# 2 second run same day: room 0
r=lg.main(args(t1,"2026-12-07")); print("2nd run same day rc",r,"registry",len(trials.read(t1/"log"/"trials.jsonl")))
# 3 next day: rescoring of non-kept: registry growth
r=lg.main(args(t1,"2026-12-08")); print("next day rc",r,"registry",len(trials.read(t1/"log"/"trials.jsonl")),"gen entries",len(yaml.safe_load((t1/"generated.yaml").read_text())))
r=lg.main(args(t1,"2026-12-09")); print("day3 rc",r,"registry",len(trials.read(t1/"log"/"trials.jsonl")))
# 4 cap bypass with future date
t3=box(); lg.main(args(t3,"2026-12-07")); 
r=lg.main(args(t3,"2027-01-07")); print("future date rc",r,"gen entries",len(yaml.safe_load((t3/"generated.yaml").read_text())))
r=lg.main(args(t3,"2026-12-08")); print("then real next day rc",r)
# 5 without --trials: nothing counted
t4=box(); r=lg.main(args(t4,"2026-12-07",trials_=False)); print("no --trials rc",r, "registry exists:", (t4/"log"/"trials.jsonl").exists(), "kept", len((t4/"log"/"generated.jsonl").read_text().splitlines()))
# 6 kept rule fails check? re-check every generated entry
for e in yaml.safe_load((t1/"generated.yaml").read_text()):
    from engine import paper_rules
    paper_rules.check({**e,"set_on":date(2026,1,1),"reason":"-"})
print("all generated entries pass paper_rules.check")
# 7 kept rules have trials line?
tk={x['key'] for x in tr}
print("kept keys in registry:", all(g['key'] in {x['key'] for x in trials.read(t1/'log'/'trials.jsonl')} for g in gl))
