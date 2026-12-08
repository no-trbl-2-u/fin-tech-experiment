import sys, os, subprocess, tempfile, json, builtins
sys.path.insert(0,"scripts"); sys.path.insert(0,".")
import seal_holdout as S
from engine import holdout
base=tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p4-sonnet/work")
def mkroot():
    r=tempfile.mkdtemp(dir=base); os.makedirs(r+"/data/verified"); 
    open(r+"/data/verified/x_daily.csv","w",newline="").write("date,open,high,low,close,volume\r\n2024-11-29,1,2,0.5,1.5,10\r\n2024-12-02,1,2,0.5,1.5,10\r\n2024-12-03,1,2,0.5,1.5,10\r\n2025-01-02,1,2,0.5,1.5,10\r\n")
    json.dump({"first_date":"2024-11-29","last_date":"2025-01-02","row_count":4},open(r+"/data/verified/x_daily.meta.json","w"),indent=2)
    return r
# 1 normal
r=mkroot(); sealed=r+"/sealed.csv"
print("normal rc",S.main(["--root",r,"--sealed",sealed]))
print(open(r+"/data/verified/x_daily.csv").read().splitlines()); print(open(sealed).read().splitlines())
# 2 re-run idempotent
print("rerun",S.main(["--root",r,"--sealed",sealed])); print(len(open(sealed).read().splitlines()))
# 3 half applied: CSV rewrite fails after sealed append
r=mkroot(); sealed=r+"/sealed.csv"
real_open=builtins.open
def bad_open(f,mode="r",*a,**k):
    if "w" in mode and str(f).endswith("x_daily.csv"): raise OSError("disk full")
    return real_open(f,mode,*a,**k)
builtins.open=bad_open
try: S.main(["--root",r,"--sealed",sealed])
except OSError as e: print("crash:",e)
builtins.open=real_open
print("after crash: csv rows",len(open(r+"/data/verified/x_daily.csv").read().splitlines())-1,"sealed rows",len(open(sealed).read().splitlines())-1)
print("rerun rc",S.main(["--root",r,"--sealed",sealed]))
print("sealed lines after rerun:",open(sealed).read().splitlines())
# 4 meta half-applied: crash on meta write
r=mkroot(); sealed=r+"/sealed.csv"
def bad2(f,mode="r",*a,**k):
    if "w" in mode and str(f).endswith(".meta.json"): raise OSError("disk full")
    return real_open(f,mode,*a,**k)
builtins.open=bad2
try: S.main(["--root",r,"--sealed",sealed])
except OSError as e: print("crash2:",e)
builtins.open=real_open
print("rerun",S.main(["--root",r,"--sealed",sealed]),"meta has split:", "holdout_split" in json.load(open(r+"/data/verified/x_daily.meta.json")))
# 5 empty root => rc 0
e=tempfile.mkdtemp(dir=base)
print("empty root rc",S.main(["--root",e,"--sealed",e+"/s.csv"]))
# 6 --rev twice duplicates
g=tempfile.mkdtemp(dir=base)
env=dict(os.environ,GIT_DIR=g+"/.git",GIT_WORK_TREE=g,GIT_AUTHOR_NAME="a",GIT_AUTHOR_EMAIL="a@a",GIT_COMMITTER_NAME="a",GIT_COMMITTER_EMAIL="a@a")
subprocess.run(["git","init","-q",g],env=env,cwd=g,check=True)
os.makedirs(g+"/data/verified"); open(g+"/data/verified/y.csv","w").write("date,open,high,low,close,volume\n2024-12-02,1,2,1,1,1\n2024-12-04,1,2,1,1,1\n")
subprocess.run("git add -A && git commit -qm x",shell=True,env=env,cwd=g,check=True)
sl=g+"/sealed.csv"
S.seal_from_rev("HEAD",["data/verified/y.csv"],sl,g); S.seal_from_rev("HEAD",["data/verified/y.csv"],sl,g)
print("rev twice:",open(sl).read().splitlines())
# 7 seal after --rev and a CSV still holding rows: duplicates
# 8 date forms
for bad in ["2024-12-03T00:00:00,1,1,1,1,1","12/05/2024,1,1,1,1,1",'"2024-12-05",1,1,1,1,1',"2024-12-5,1,1,1,1,1"]:
    try: print(bad[:12], holdout.split_rows(["date,o","2024-12-02,1",bad]))
    except holdout.HoldoutError as e: print(bad[:12],"->refused",e)
# 9 BOM header / uppercase
print(holdout.split_rows(["Date,open","2025-01-01,1"]))
