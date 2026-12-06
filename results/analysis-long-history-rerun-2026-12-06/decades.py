"""By-decade view for experiment 0021 (as 0015 reported): return and max drawdown of the rule and the benchmark in
each decade, from the weekly curve of the registered spec. A view, not an attempt; nothing after 2015-12-31 scored.

  python results/analysis-long-history-rerun-2026-12-06/decades.py   # from the repo root; writes decades.json
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.grid import load_spec, run_grid  # noqa: E402


def dd(xs):
    peak, worst = xs[0], 0.0
    for x in xs:
        peak = max(peak, x)
        worst = max(worst, 1 - x / peak)
    return worst


res = run_grid(load_spec(str(ROOT / "docs/checkins/2026-12-06a-grid.yaml"), root=ROOT), keep_curves=True)
curve = res["results"][0]["curve"]
out, prev = {}, None
for dec in sorted({int(p[0][:3]) * 10 for p in curve}):
    pts = [p for p in curve if int(p[0][:3]) * 10 == dec]
    if prev is not None:
        pts = [prev] + pts                     # start from the last point of the decade before
    s, b = [p[1] for p in pts], [p[2] for p in pts]
    ret, bret, sdd, bdd = s[-1] / s[0] - 1, b[-1] / b[0] - 1, dd(s), dd(b)
    out[f"{dec}s"] = {"ret": ret, "bret": bret, "dd": sdd, "bdd": bdd,
                      "two_limb_pass": bool(ret >= bret and bdd > 0 and sdd <= 0.75 * bdd)}
    prev = pts[-1]
(Path(__file__).parent / "decades.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps(out, indent=1))
