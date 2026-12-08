import sys, json, io, contextlib, shutil, yaml, os
sys.path.insert(0, "scripts")
from common import *
shutil.rmtree(W, ignore_errors=True)
import run_grid
from engine import trials, grid
make_csv(f"{W}/spy.csv", date(2021,1,4), date(2026,12,31), seed=3)       # rows far past tuning end
os.makedirs(f"{W}/exp", exist_ok=True)
def exp(id_, n, status="counts"):
    open(f"{W}/exp/{id_}-t.md","w").write(f"# e\n\n- id: {id_}\n- status: {status}\n- grid size: {n}\n")
def spec(name, **kw):
    s = {"symbols":["SPY"],"csv":{"SPY":f"{W}/spy.csv"},"window":{"start":"2022-01-03","end":"2026-12-02"},
         "strategies":[{"name":"buyhold"},{"name":"trend","months":[3,6]}],"dials":{"cost_multiplier":[1,2]}}
    s.update(kw); p=f"{W}/{name}.yaml"; yaml.safe_dump(s, open(p,"w")); return p
def go(args):
    err, out = io.StringIO(), io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
        try: rc = run_grid.main(args)
        except Exception as e: rc = f"EXC {type(e).__name__}: {e}"
    return rc, err.getvalue().strip()[-200:], out.getvalue().strip().splitlines()[-4:]
exp("0100", 6)
tp = f"{W}/log/trials.jsonl"
# A: window.end way past, holdout_years=2  -> tuning end
rc = go(["--spec", spec("a"), "--experiment","0100","--out",f"{W}/g1.json","--experiments-dir",f"{W}/exp","--trials",tp])
print("A", rc[0], rc[2][-3:]); r = json.load(open(f"{W}/g1.json")); print("  tuning_end", r["meta"]["tuning_end"], "result end", {x["metrics"]["end"] for x in r["results"]})
# B: window.end absurd (2040) holdout_years 2
rc = go(["--spec", spec("b", window={"start":"2022-01-03","end":"2040-01-01"}), "--experiment","0100","--out",f"{W}/g2.json","--experiments-dir",f"{W}/exp"])
r = json.load(open(f"{W}/g2.json")); print("B", rc[0], r["meta"]["tuning_end"])
# C: holdout_years 1 refused
print("C", go(["--spec", spec("c", holdout_years=1), "--experiment","0100","--out",f"{W}/g3.json","--experiments-dir",f"{W}/exp"])[:2])
# D: window.end earlier than 2024: tuning_end then 
rc = go(["--spec", spec("d", window={"start":"2022-01-03","end":"2025-06-30"}), "--experiment","0100","--out",f"{W}/g4.json","--experiments-dir",f"{W}/exp"])
r = json.load(open(f"{W}/g4.json")); print("D", rc[0], r["meta"]["tuning_end"], r["meta"]["holdout_starts_after"])
# E: trials counting: rerun same experiment, new out name
n0 = len(trials.read(tp)); print("E lines after A:", n0)
rc = go(["--spec", spec("a"), "--experiment","0100","--out",f"{W}/g1b.json","--experiments-dir",f"{W}/exp","--trials",tp]); print("  rerun same spec:", rc[2][-4:-2], len(trials.read(tp)))
# F: changed argument: different capital, same experiment id
rc = go(["--spec", spec("f", capital=500000), "--experiment","0100","--out",f"{W}/g1c.json","--experiments-dir",f"{W}/exp","--trials",tp]); print("F capital changed ->", len(trials.read(tp)), "lines (was", n0, ")")
# G: changed costs/limits file
import copy
lim = yaml.safe_load(open("config/limits.yaml")); print("  limits keys", list(lim)[:8])
lim2 = dict(lim); lim2["max_position_pct"]=10 if "max_position_pct" in lim2 else 10
yaml.safe_dump(lim2, open(f"{W}/lim2.yaml","w"))
rc = go(["--spec", spec("g", limits=f"{W}/lim2.yaml"), "--experiment","0100","--out",f"{W}/g1d.json","--experiments-dir",f"{W}/exp","--trials",tp]); print("G limits changed ->", len(trials.read(tp)), "lines")
# H: different window start, same exp
rc = go(["--spec", spec("h", window={"start":"2022-06-01","end":"2026-12-02"}), "--experiment","0100","--out",f"{W}/g1e.json","--experiments-dir",f"{W}/exp","--trials",tp]); print("H start changed ->", len(trials.read(tp)), "lines")
# I: corrupted registry -> out file left, no lines
open(f"{W}/bad.jsonl","w").write("not json")
rc = go(["--spec", spec("a"), "--experiment","0100","--out",f"{W}/g5.json","--experiments-dir",f"{W}/exp","--trials",f"{W}/bad.jsonl"]); print("I", rc[0][:100] if isinstance(rc[0],str) else rc[0], "out exists:", os.path.exists(f"{W}/g5.json"))
rc = go(["--spec", spec("a"), "--experiment","0100","--out",f"{W}/g5.json","--experiments-dir",f"{W}/exp","--trials",tp]); print("  rerun same out:", rc[0], rc[1][:80])
# J: grid without --trials: not counted
print("J lines unchanged by g2/g4 (no --trials):", len(trials.read(tp)))
