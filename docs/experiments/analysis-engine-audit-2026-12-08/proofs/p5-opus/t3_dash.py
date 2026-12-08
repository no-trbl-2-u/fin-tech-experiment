"""build_dashboard: rows_for labels, collisions, passes() vs stored gate."""
import json, sys, shutil
from pathlib import Path
sys.path.insert(0, "scripts")
import build_dashboard as bd
S = Path("/tmp/engine-audit-proofs/p5-opus/t3"); shutil.rmtree(S, ignore_errors=True); S.mkdir()
def res(combo, tr, ddr, cvr=0.5, gate=None):
    m = {"total_return": tr, "cagr": 0.1, "max_drawdown": 0.2 * ddr / 0.8 if ddr else 0.1, "dd_ratio": ddr,
         "start_equity": 2000, "end_equity": 2000 * (1 + tr), "realised_pnl": 0, "trades": 1, "refusals": 0,
         "benchmark_total_return": 0.5, "benchmark_max_drawdown": 0.25, "start": "2016-01-04", "end": "2024-12-02",
         "cvar_ratio": cvr, "cvar_ok": cvr is not None and cvr <= 0.75}
    m["gate_pass"] = gate if gate is not None else (tr >= 0.5 and ddr is not None and ddr <= 0.75 and m["cvar_ok"])
    return {"combo": combo, "metrics": m}
R = [res({"symbol": "QQQ", "strategy": "trend", "months": 12, "cost_multiplier": 1}, 0.60, 0.70),
     res({"symbol": "QQQ", "strategy": "tsmom", "months": 12, "cost_multiplier": 1}, 0.30, 0.90),
     res({"symbol": "QQQ", "strategy": "buyhold", "cost_multiplier": 1}, 0.90, 1.2),
     res({"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15, "cost_multiplier": 1}, 0.55, 0.6),
     res({"symbol": "QQQ", "strategy": "regime", "regimes": ["bull"], "cost_multiplier": 1}, 0.4, 0.5),
     res({"symbol": "SPY", "strategy": "trend", "months": 10, "max_position_pct": 25}, 0.52, 0.70),
     res({"symbol": "SPY", "strategy": "trend", "months": 10, "max_position_pct": 50}, 0.40, 0.70),
     res({"symbol": "IWM", "strategy": "trend", "months": 6, "cost_multiplier": 1}, 0.51, 0.75004)]
(S / "grid-0950.json").write_text(json.dumps({"results": R}))
rows = bd.rows_for("0950", S)
for x, r in zip(R, rows):
    print(f"combo {x['combo']!s:85} -> s={r['s']:6} label='{bd.label(r)}' passes()={bd.passes(r)} stored gate_pass={x['metrics']['gate_pass']}")
keys = {}
for r in rows:
    if r["cm"] == 1 or True:
        keys.setdefault("|".join(map(str, (r["sym"], r["s"], r["out"], r["cm"]))), []).append(r["ret"])
print("template Map keys (last wins):", {k: v for k, v in keys.items() if len(v) > 1})
print("headline:", bd.headline(rows, 0.24)[0])
# dd_ratio None (benchmark never fell)
try:
    (S / "grid-0951.json").write_text(json.dumps({"results": [res({"symbol": "QQQ", "strategy": "buyhold"}, 0.6, None)]}))
    bd.rows_for("0951", S)
except Exception as e:
    print("dd_ratio None:", type(e).__name__, e)
