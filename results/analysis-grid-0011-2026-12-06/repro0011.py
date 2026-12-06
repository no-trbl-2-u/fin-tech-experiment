"""Re-run grid-0011's spec on tuning-window copies of the bars, with whichever engine is on sys.path[0].

usage: python -I repro0011.py <engine_root> <data_dir> <stored grid json> <out json>
data_dir holds spy.csv, qqq.csv, ief.csv cut at 2024-12-02 (no later row exists in them).
"""
import json
import sys
from pathlib import Path

root, data, stored, out = sys.argv[1:5]
sys.path.insert(0, root)
from engine import grid  # noqa: E402

spec = {"symbols": ["SPY", "QQQ"],
        "csv": {"SPY": f"{data}/spy.csv", "QQQ": f"{data}/qqq.csv", "IEF": f"{data}/ief.csv"},
        "benchmark": {"symbol": "SPY", "csv": f"{data}/spy.csv"},
        "window": {"start": "2016-01-04", "end": "2026-12-02"}, "holdout_years": 2, "capital": 2000,
        "limits": f"{root}/config/limits.yaml", "costs": f"{root}/config/costs.yaml",
        "strategies": [{"name": "trend", "months": [6], "out": "IEF"},
                       {"name": "trend_weekly", "weeks": [26, 40], "out": "IEF"}],
        "dials": {"cost_multiplier": [1]}}
res = grid.run_grid(grid.load_spec(spec, root=root))
reg = {json.dumps(r["combo"], sort_keys=True): r["metrics"] for r in json.loads(Path(stored).read_text())["results"]}
rows = []
for r in res["results"]:
    k = json.dumps(r["combo"], sort_keys=True)
    m, s = r["metrics"], reg.get(k)
    rows.append({"combo": r["combo"], "total_return": m["total_return"], "max_drawdown": m["max_drawdown"],
                 "refusals": m["refusals"], "trades": m["trades"], "gate_pass": m["gate_pass"],
                 "stored": None if s is None else {"total_return": s["total_return"],
                                                   "max_drawdown": s["max_drawdown"], "refusals": s["refusals"],
                                                   "trades": s["trades"], "gate_pass": s["gate_pass"]},
                 "match": s is not None and abs(s["total_return"] - m["total_return"]) < 1e-9
                 and abs(s["max_drawdown"] - m["max_drawdown"]) < 1e-9})
Path(out).write_text(json.dumps({"tuning_end": res["meta"]["tuning_end"], "rows": rows}, indent=1))
print(sum(r["match"] for r in rows), "of", len(rows), "match")
