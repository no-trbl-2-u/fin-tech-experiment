import sys, json, tempfile, os, shutil
from datetime import date, timedelta
from pathlib import Path
R="/home/user/fin-tech-experiment"
sys.path[:0]=[R, R+"/scripts"]
import loop_archive as la, yaml
t=Path(tempfile.mkdtemp())
N=45
ds=[(date(2026,6,1)+timedelta(days=i)).isoformat() for i in range(N)]
def curve(r): return [[d,1000*(1+r*i/(N-1))] for i,d in enumerate(ds)]
IN={"symbol":"QQQ","strategy":"buyhold"}
G1={"symbol":"QQQ","strategy":"trend","months":6}
G2={"symbol":"QQQ","strategy":"trend","months":8}
def fwd(extra_first=None):
    res=[{"rule":IN,"current":True,"total_return":0.10,"curve":curve(0.10)},
         {"rule":G1,"generated":True,"total_return":0.05,"curve":curve(0.05)},
         {"rule":G2,"generated":True,"total_return":0.15,"curve":curve(0.15)}]
    if extra_first: res.insert(0,extra_first)
    return {"results":res}
def setup(gen_text, fw=None, arch=None):
    d=Path(tempfile.mkdtemp(dir=t))
    (d/"rules.yaml").write_text("symbol: QQQ\nstrategy: buyhold\nset_on: 2026-06-01\nreason: x\n")
    (d/"gen.yaml").write_text(gen_text)
    (d/"fwd.json").write_text(json.dumps(fw or fwd()))
    if arch is not None: (d/"arch.yaml").write_text(arch)
    return d
def run(d, extra=()):
    return la.main(["--forward",str(d/"fwd.json"),"--rules",str(d/"rules.yaml"),"--generated",str(d/"gen.yaml"),"--archive",str(d/"arch.yaml"),"--date","2026-07-20",*extra])
gen="# c\n- {symbol: QQQ, strategy: trend, months: 6}\n- {symbol: QQQ, strategy: trend, months: 8}\n"
# 1 basic
d=setup(gen); rc=run(d); print("1 rc",rc); print((d/"gen.yaml").read_text()); print((d/"arch.yaml").read_text())
# 2 run again same files: nothing new
rc=run(d); print("2 rerun rc",rc)
# 3 stale duplicate: rule in both archive and generated (crash window) -> archived twice?
d=setup(gen, arch=(d/"arch.yaml").read_text())
rc=run(d); a=yaml.safe_load((d/"arch.yaml").read_text()); print("3 rc",rc,"archive entries",len(a),[ (e['months'],e['archived_on']) for e in a])
# 4 generated entry with extra meta key
d=setup("- {symbol: QQQ, strategy: trend, months: 6, set_on: 2026-01-01}\n")
try: print("4 rc",run(d))
except Exception as e: print("4 EXC",type(e).__name__,e)
# 5 generated entry with 'reason' key (a FIELD name) 
d=setup("- {symbol: QQQ, strategy: trend, months: 6, reason: hello}\n")
try: print("5 rc",run(d)); print((d/"arch.yaml").read_text())
except Exception as e: print("5 EXC",type(e).__name__,e)
# 6 forward has an earlier entry with same rule key but no curve (e.g. duplicate)
d=setup(gen, fw=fwd({"rule":G1,"status":"x","total_return":None}))
print("6 rc",run(d), "(G1 judged on first entry; expect 10 if first no curve)")
# 7 archive file w/o trailing newline, comment only
d=setup(gen, arch="# hdr"); print("7 rc",run(d)); print(repr((d/"arch.yaml").read_text()[:80]))
# 8 write failure of generated -> archive restored
d=setup(gen); orig=la._write_new
def boom(p,data):
    if str(p).endswith("gen.yaml"): raise OSError("x")
    return orig(p,data)
la._write_new=boom
print("8 rc",run(d),"archive exists:",(d/"arch.yaml").exists()); la._write_new=orig
# 9 partial append failure
d=setup(gen, arch="- {symbol: SPY, strategy: buyhold, archived_on: '2026-01-01', reason: r, sessions: 40, return: 0.1, rule_in_force_return: 0.2}\n")
before=(d/"arch.yaml").read_text()
oa=la._append
def partial(p,data):
    with open(p,"ab") as f: f.write(data[:30])
    raise OSError("disk full")
la._append=partial
print("9 rc",run(d)); after=(d/"arch.yaml").read_text(); print("archive changed:",before!=after); 
try: print(la.read_archive(str(d/"arch.yaml")))
except Exception as e: print("   archive now unreadable:",e)
la._append=oa
rc=run(d); print("   rerun rc",rc)
