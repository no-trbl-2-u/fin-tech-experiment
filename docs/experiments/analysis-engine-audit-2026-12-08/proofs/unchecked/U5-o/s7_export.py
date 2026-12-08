import json, os, sys, tempfile, copy
from pathlib import Path
sys.path.insert(0, "/home/user/fin-tech-experiment/scripts")
import export_curves as ec
from engine import grid
D = Path(tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(__file__))))
(D / "results").mkdir()
ec.ROOT = D
def metrics(c): return {"total_return": 0.1 * c.get("months", 1), "max_drawdown": 0.2}
def stored_for(spec):
    return {"results": [{"combo": c, "metrics": metrics(c)} for c in grid.expand(spec)]}
base = {"symbols": ["SPY"], "strategies": [("trend", 6, None, None), ("trend", 10, None, None)], "dials": {}, "montecarlo": {"n": 1}}
SPECS = {}
grid.load_spec = lambda p, root=None: copy.deepcopy(SPECS[p])
grid.run_grid = lambda spec, keep_curves=False: {"results": [{"combo": c, "metrics": metrics(c), "curve": [["2020-01-03", 1]]} for c in grid.expand(spec)]}
# 1) grid run without a cost_multiplier dial
SPECS["a"] = base
(D / "results" / "grid-0001.json").write_text(json.dumps(stored_for(base)))
print("no cost dial -> curves exported:", len(ec.export([("0001", "a")])), "of", len(grid.expand(base)), "stored")
# 2) spec edited after the run: one combination dropped from the spec
run_spec = copy.deepcopy(base); run_spec["dials"] = {"cost_multiplier": [1]}
(D / "results" / "grid-0002.json").write_text(json.dumps(stored_for(run_spec)))
edited = copy.deepcopy(run_spec); edited["strategies"] = [("trend", 6, None, None)]
SPECS["b"] = edited
print("edited spec -> curves exported:", len(ec.export([("0002", "b")])), "of", len(grid.expand(run_spec)), "stored; no error")
# 3) NaN stored total_return passes the check
nan = stored_for(run_spec); nan["results"][0]["metrics"]["total_return"] = float("nan")
(D / "results" / "grid-0003.json").write_text(json.dumps(nan)); SPECS["c"] = run_spec
print("stored NaN -> exported without mismatch:", len(ec.export([("0003", "c")])))
