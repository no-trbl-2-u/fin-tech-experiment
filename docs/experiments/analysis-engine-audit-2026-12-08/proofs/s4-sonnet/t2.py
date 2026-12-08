import json, os, tempfile, datetime as dt, threading
from engine import trials, loop_log, holdout, paper_rules, idea
tmp=tempfile.mkdtemp()
# holdout_hits gaps
cases={
 "start in holdout, end after holdout":{"start":"2025-01-02","end":"2027-01-05"},
 "end after holdout only":{"end":"2027-01-05"},
 "end==2026-12-02":{"start":"2016-01-04","end":"2026-12-02"},
 "end==2024-12-02 (ok)":{"start":"2016-01-04","end":"2024-12-02"},
 "end==2024-12-03":{"start":"2016-01-04","end":"2024-12-03"},
 "curve only":{"curve":[["2025-03-03",100.0],["2025-03-04",101.0]]},
 "last_bar key":{"last_bar":"2025-03-04"},
 "window dict":{"window":{"start":"2020-01-01","end":"2025-03-04"}},
 "window list":{"window":["2020-01-01","2025-03-04"]},
 "as list of ends":{"end":["2025-03-04"]},
}
for k,v in cases.items(): print("HITS",k,holdout.holdout_hits(v))
# clamp
class B: 
    def __init__(s,d): s.date=d
print("clamp",[b.date for b in holdout.clamp([B(dt.date(2024,12,2)),B(dt.date(2024,12,3))])])
try: print(holdout.clamp([B(dt.datetime(2024,12,3,0,0))]))
except Exception as e: print("clamp datetime",type(e).__name__)
# seal_file
csv=os.path.join(tmp,"a.csv"); sealed=os.path.join(tmp,"sealed","holdout.csv")
open(csv,"w").write("date,open,high,low,close,volume\n2024-12-02,1,1,1,1,1\n2024-12-03,2,2,2,2,2\n2024-12-04,3,3,3,3,3\n")
print("seal",holdout.seal_file(csv,sealed,source="a"),holdout.seal_file(csv,sealed,source="a"))
print(open(sealed).read()); print(open(csv).read())
# is_sealed_path
for p in ["data/sealed/holdout.csv","/x/data/sealed/h.csv","/x/data/Sealed/h.csv","/x/data/sealed2/h.csv","data/forward/QQQ.csv"]:
    print("sealed?",p,holdout.is_sealed_path(p),"fwd?",holdout.is_forward_path(p))
# symlink
os.makedirs(os.path.join(tmp,"data","sealed"),exist_ok=True); open(os.path.join(tmp,"data","sealed","h.csv"),"w").write("x")
os.symlink(os.path.join(tmp,"data","sealed","h.csv"),os.path.join(tmp,"ln.csv"))
print("symlink sealed",holdout.is_sealed_path(os.path.join(tmp,"ln.csv")))
# loop_log append race
log=os.path.join(tmp,"d.jsonl")
r={"symbol":"QQQ","strategy":"buyhold"}
def dec(): return {"date":"2026-12-07","action":"kept","rule_before":r,"rule_after":r,"reason":"x","forward_days":1,"attempt_count":1}
orig=loop_log._load; bar=threading.Barrier(2)
def slow(p):
    out=orig(p); 
    try: bar.wait(2)
    except Exception: pass
    return out
loop_log._load=slow
ts=[threading.Thread(target=loop_log.append,args=(log,dec())) for _ in range(2)]
[t.start() for t in ts]; [t.join() for t in ts]
loop_log._load=orig
print("lines in log",open(log).read().count("\n"))
try: loop_log.read(log)
except Exception as e: print("read after race:",e)
# trials append race
p=os.path.join(tmp,"t.jsonl")
ln=trials.line("grid",{"symbol":"QQQ","strategy":"buyhold"},("2016-01-04","2024-12-02"),run="r",recorded="2026-12-08")
oread=trials.read; bar2=threading.Barrier(2)
def slowr(path):
    o=oread(path)
    try: bar2.wait(2)
    except Exception: pass
    return o
trials.read=slowr
ts=[threading.Thread(target=trials.append,args=(p,[ln])) for _ in range(2)]
[t.start() for t in ts]; [t.join() for t in ts]
trials.read=oread
print("trial lines",len(trials.read(p)),"n",trials.counts(trials.read(p)))
