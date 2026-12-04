"""Re-run the combinations of registered grids and export weekly equity curves for the dashboard.

Reproduction only: same spec, same settings, so it adds no tuning attempts. Every re-run is
checked against the stored result (total return and max drawdown must match), else it stops.
  python3 scripts/export_curves.py --out docs/checkins/ck2-curves.json 0006:docs/checkins/2026-12-04d-grid.yaml ...
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import grid  # noqa: E402


class CurveMismatch(Exception):
    pass


def export(runs, cost=1.0):
    """[(exp, spec_path)] -> list of {exp, combo, curve}; raises CurveMismatch on any difference."""
    out = []
    for exp, spec_path in runs:
        spec = grid.load_spec(spec_path, root=ROOT)
        spec["montecarlo"] = None
        spec["dials"]["cost_multiplier"] = [cost]
        stored = json.loads((ROOT / "results" / f"grid-{exp}.json").read_text())["results"]
        for r in grid.run_grid(spec, keep_curves=True)["results"]:
            match = [s for s in stored if s["combo"] == r["combo"]]
            if not match:
                continue
            m, sm = r["metrics"], match[0]["metrics"]
            if abs(m["total_return"] - sm["total_return"]) > 1e-9 or abs(m["max_drawdown"] - sm["max_drawdown"]) > 1e-9:
                raise CurveMismatch(f"{exp} {r['combo']}: {m['total_return']} vs {sm['total_return']}")
            out.append({"exp": exp, "combo": r["combo"], "curve": r["curve"]})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--cost", type=float, default=1.0, help="keep only this cost multiplier")
    ap.add_argument("runs", nargs="+", help="EXP:SPEC pairs")
    a = ap.parse_args(argv)
    try:
        out = export([tuple(x.split(":", 1)) for x in a.runs], a.cost)
    except CurveMismatch as e:
        print(f"MISMATCH {e}", file=sys.stderr)
        return 1
    Path(a.out).write_text(json.dumps(out, separators=(",", ":")))
    print(f"wrote {a.out}: {len(out)} curves, all match stored results")
    return 0


if __name__ == "__main__":
    sys.exit(main())
