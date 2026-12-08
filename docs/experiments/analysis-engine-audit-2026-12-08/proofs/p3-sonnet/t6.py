import sys, os, json, tempfile
from pathlib import Path
sys.path.insert(0, "scripts")
import export_curves as ec
tmp = Path(tempfile.mkdtemp()); (tmp/"results").mkdir()
ec.ROOT = tmp
# stored grid has combos at cost 1.0 and 2.0, but the spec at re-run gets cost_multiplier=[1.0] -> combos carry cost_multiplier 1.0
stored = {"results": [{"combo": {"symbol": "SPY", "strategy": "buyhold", "cost_multiplier": 1.5}, "metrics": {"total_return": 0.1, "max_drawdown": 0.2}}]}
(tmp/"results"/"grid-0006.json").write_text(json.dumps(stored))
class G:
    @staticmethod
    def load_spec(p, root=None): return {"dials": {}, "montecarlo": 1}
    @staticmethod
    def run_grid(spec, keep_curves=False):
        return {"results": [{"combo": {"symbol": "SPY", "strategy": "buyhold", "cost_multiplier": spec["dials"]["cost_multiplier"][0]},
                             "metrics": {"total_return": 0.1, "max_drawdown": 0.2}, "curve": [[ "2020-01-01", 1.0]]}]}
ec.grid = G
out = tmp/"o.json"
rc = ec.main(["--out", str(out), "0006:spec.yaml"])
print("exit", rc, "file:", out.read_text())
