import sys, json, os, tempfile
sys.path.insert(0,"scripts"); sys.path.insert(0,".")
import alerts
d=tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p4-sonnet/work")
def rec(seq,kind,payload): return {"seq":seq,"kind":kind,"payload":payload}
def w(name,recs):
    p=d+"/"+name
    open(p,"w").write("".join(json.dumps(r)+"\n" for r in recs)); return p
def run(*a):
    t,b=d+"/t.txt",d+"/b.txt"
    for f in (t,b):
        if os.path.exists(f): os.remove(f)
    rc=alerts.main([*a,"--title-out",t,"--body-out",b])
    return rc, (open(t).read() if os.path.exists(t) else None), (open(b).read() if os.path.exists(b) else None)
base=w("base.jsonl",[rec(1,"decision",{}),rec(2,"refusal",{"source":"governor","reasons":["old"]})])
# 1 clean: only decision new
led=w("led.jsonl",[rec(1,"decision",{}),rec(2,"refusal",{"source":"governor","reasons":["old"]}),rec(3,"decision",{}),rec(4,"order",{})])
print("clean:",run("--ledger",led,"--baseline",base)[0])
# 2 stale-pending / failed with missing ledger
print("failed no ledger:",run("--ledger",d+"/none.jsonl","--baseline",d+"/none2.jsonl","--failed")[0])
# 3 refusal new
led2=w("led2.jsonl",[rec(1,"decision",{}),rec(2,"refusal",{"source":"governor","reasons":["old"]}),rec(3,"refusal",{"source":"stop","reasons":["stop flag"]})])
print("new refusal:",run("--ledger",led2,"--baseline",base)[0])
# 4 baseline longer than ledger (truncated/corrupt remote) -> new refusals hidden
big=w("big.jsonl",[rec(i,"note",{}) for i in range(1,10)])
led3=w("led3.jsonl",[rec(1,"decision",{}),rec(2,"refusal",{"source":"governor","reasons":["x"]})])
print("baseline longer than ledger:",run("--ledger",led3,"--baseline",big)[0])
# 5 secrets scrub
secret={"source":"governor","reasons":["acct PA3ABCD12345 key PKABCDEFGHIJKLMNOP1 sec abcDEFghi-jkl_mnoPQRstuvWXYZ0123456789ab== id 12345678 PA3X7Y8Z9W1Q token ghp_abcdefghijklmnopqrstuvwxyz0123"]}
led4=w("led4.jsonl",[rec(1,"refusal",secret)])
rc,t,b=run("--ledger",led4)
print(b)
# 6 empty stop path / none
print("stop '':",run("--ledger",led,"--baseline",base,"--stop-path","")[0])
print("stop missing ok:",run("--ledger",led,"--baseline",base,"--stop-path",d+"/nostop")[0])
open(d+"/STOP","w").close()
print("stop present:",run("--ledger",led,"--baseline",base,"--stop-path",d+"/STOP")[0])
# 7 key stable across counts
a=alerts.alert_key({"failed":True,"experiment":"0001"}); b2=alerts.alert_key({"failed":True,"experiment":"0001","refusals":[]})
print("key", a==b2)
# 8 summary mode
sp=d+"/s.json"; json.dump({"failed":False,"refusals":[],"reconcile":[]},open(sp,"w"))
print("summary clean:",run("--summary",sp)[0])
json.dump({"failures":["boom"]},open(sp,"w")); print("summary failures:",run("--summary",sp)[0])
# 9 seq tie: run appended records but ledger.seq restarts (fresh ledger since fetch failed) 
fresh=w("fresh.jsonl",[rec(1,"decision",{}),rec(2,"refusal",{"source":"governor","reasons":["r"]})])
print("fresh ledger w/ stale big baseline:",run("--ledger",fresh,"--baseline",base)[0])
