import sys, json, io, contextlib, shutil, yaml, os
sys.path.insert(0, "scripts")
from common import *
shutil.rmtree(W, ignore_errors=True)
import run_grid
from engine import trials
make_csv(f"{W}/spy.csv", date(2021,1,4), date(2025,2,28), seed=3)
os.makedirs(f"{W}/exp", exist_ok=True)
open(f"{W}/exp/0100-t.md","w").write("- status: counts\n- grid size: 4\n")
s = {"symbols":["SPY"],"csv":{"SPY":f"{W}/spy.csv"},"window":{"start":"2022-01-03","end":"2026-12-02"},
     "strategies":[{"name":"trend","months":[3]},{"name":"trend","months":[3]},{"name":"buyhold"},{"name":"buyhold"}],"dials":{}}
yaml.safe_dump(s, open(f"{W}/s.yaml","w"))
tp=f"{W}/t.jsonl"
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    rc = run_grid.main(["--spec",f"{W}/s.yaml","--experiment","0100","--out",f"{W}/g.json","--experiments-dir",f"{W}/exp","--trials",tp])
r = json.load(open(f"{W}/g.json"))
print("rc",rc,"attempt_count",r["meta"]["attempt_count"],"registry lines",len(trials.read(tp)))
