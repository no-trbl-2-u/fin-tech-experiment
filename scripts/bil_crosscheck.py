"""BIL cross-check (plan 23 chunk 23.4): the rule in force with idle cash at the rate file vs rotated into BIL bars.

Runs the two specs through engine.grid (load_spec, run_grid) and writes ONLY to
results/analysis-bil-crosscheck-2026-12-18/. It is an analysis, not an experiment: it needs no registered
docs/experiments entry and adds no attempt (owner, round 18, 2026-12-17). Tuning window only; the engine
drops the holdout.

usage: python3 scripts/bil_crosscheck.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import grid  # noqa: E402

OUT = ROOT / "results" / "analysis-bil-crosscheck-2026-12-18"
SPECS = {"rate-file": "docs/checkins/2026-12-18a-bil-crosscheck-rate-file.yaml",
         "bil-bars": "docs/checkins/2026-12-18b-bil-crosscheck-bil-bars.yaml"}
TOLERANCE_POINTS = 0.30       # plan 23 A1


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    cagr = {}
    for arm, path in SPECS.items():
        res = grid.run_grid(grid.load_spec(path, root=str(ROOT)))
        (OUT / f"{arm}.json").write_text(json.dumps(res, indent=1, default=str))
        m = res["results"][0]["metrics"]
        cagr[arm] = m["cagr"]
        print(f"{arm}: total {m['total_return']:.4f}  a year {m['cagr']*100:.3f}%  fills {m['trades']}  "
              f"max drawdown {m['max_drawdown']*100:.2f}%  cash interest {m.get('cash_interest')}  "
              f"tuning end {res['meta']['tuning_end']}")
    diff = (cagr["bil-bars"] - cagr["rate-file"]) * 100
    print(f"difference (BIL bars minus rate file): {diff:+.3f} points a year; "
          f"{'INSIDE' if abs(diff) <= TOLERANCE_POINTS else 'OUTSIDE'} the tolerance of {TOLERANCE_POINTS} points")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
