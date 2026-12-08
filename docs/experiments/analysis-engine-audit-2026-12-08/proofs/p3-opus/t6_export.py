import sys, json, tempfile
from pathlib import Path
sys.path.insert(0, "scripts")
import export_curves as ec
root = Path(tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p3-opus/work")); (root/"results").mkdir()
# A stored grid whose combos carry no cost_multiplier key (a grid run without that dial),
# and a re-run that returns different numbers for the same rule.
(root/"results"/"grid-9001.json").write_text(json.dumps({"results": [
    {"combo": {"symbol": "SPY", "strategy": "buyhold"}, "metrics": {"total_return": 0.50, "max_drawdown": 0.20}}]}))
ec.ROOT = root
ec.grid.load_spec = lambda p, root=None: {"dials": {}, "montecarlo": None}
ec.grid.run_grid = lambda spec, keep_curves=False: {"results": [
    {"combo": {"symbol": "SPY", "strategy": "buyhold", **{k: v[0] for k, v in spec["dials"].items()}},
     "metrics": {"total_return": 0.10, "max_drawdown": 0.05}, "curve": [["2020-01-01", 1]]}]}
out = root/"o.json"
rc = ec.main(["--out", str(out), "9001:x.yaml"])
print("exit", rc, "written:", out.read_text())
