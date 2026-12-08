from common import *
import subprocess, io, contextlib
tmp=tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p1-sonnet")
def w(name, obj, y=False):
    p=os.path.join(tmp,name)
    open(p,"w").write(yaml.safe_dump(obj) if y else json.dumps(obj)); return p
def rule_file(name, r): return w(name, {**r,"set_on":"2026-12-03","set_by":"claude","reason":"x"}, True)
fd=fwd(70); fp=w("fwd.json",fd)
b=rule_file("before.yaml",RULES[0]); a=rule_file("after.yaml",RULES[1])
log=os.path.join(tmp,"dec.jsonl"); tr=os.path.join(tmp,"trials.jsonl")
def run(*args):
    out=io.StringIO(); err=io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc=LD.main(list(args))
    return rc,out.getvalue().strip(),err.getvalue().strip()
rd=os.path.join(tmp,"emptyres"); os.makedirs(rd)
base=["--log",log,"--forward",fp,"--trials",tr,"--results-dir",rd,"--reason","r"]
# 1. strong change passes?
rc,o,e=run(*base,"--date","2026-12-20","--before",b,"--after",a)
print("1 change rc",rc,o[:200],e[:300])
# 2. exit-10 bypass: same day again, different after
a2=rule_file("after2.yaml",RULES[2])
rc,o,e=run(*base,"--date","2026-12-20","--before",a,"--after",a2)
print("2 same day second run with a different rule: rc",rc,o[:150])
# 3. future date wedges the log
rc,o,e=run(*base,"--date","2027-06-01","--before",a,"--after",a)
print("3 future date rc",rc,o[:120])
rc,o,e=run(*base,"--date","2026-12-21","--before",a,"--after",a)
print("3b next real day rc",rc,e[:200])
# 4. stale forward: forward last_date Dec 2026 ... date much later
log2=os.path.join(tmp,"dec2.jsonl")
rc,o,e=run("--log",log2,"--forward",fp,"--reason","r","--date","2027-03-01","--before",b,"--after",b,"--new-rules-tried","0","--first-count","154")
print("4 stale forward (last_date",fd["last_date"],") rc",rc,o[:200])
# 5 chain break accepted
rc,o,e=run("--log",log2,"--forward",fp,"--reason","r","--date","2027-03-02","--before",a2,"--after",a2,"--new-rules-tried","0")
print("5 chain break (prev after =",loop_log.rule_key(RULES[0]),") rc",rc,o[:150])
