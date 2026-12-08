"""The observed yearly Sharpe a challenger needs to clear the ADR-0036 Deflated Sharpe bar (0.95).

Reads no bars. Inputs: the trial registry on the paper-config branch (for N) and the spread of daily
Sharpes across trials from the 2026-12-05 audit (the registry's grid rows carry no return series).
Run from the repo root:  python results/analysis-loop-tightening-2026-12-08/power_check.py
"""
import json
import math
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import overfit, trials  # noqa: E402

VAR = 2.134e-4          # variance of daily Sharpe across trials (results/analysis-audit-2026-12-05, stream 0)
BAR = 0.95              # ADR-0036 limb 4
SESSIONS = (60, 252, 756)


def need(n, T):
    """Smallest observed yearly Sharpe with DSR >= BAR at n trials and T sessions (normal returns)."""
    lo, hi = 0.0, 2.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if overfit.dsr(mid, VAR, n, T, 0.0, 3.0) >= BAR:
            hi = mid
        else:
            lo = mid
    return round(hi * math.sqrt(252), 2)


def main():
    raw = subprocess.run(["git", "show", "origin/paper-config:log/trials.jsonl"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    c = trials.counts([json.loads(x) for x in raw.splitlines() if x.strip()])
    out = {"registry": {k: c[k] for k in ("n", "distinct", "effective")}, "var_daily_sharpe": VAR, "bar": BAR,
           "needed_yearly_sharpe": {str(n): {str(T): need(n, T) for T in SESSIONS}
                                    for n in (c["distinct"], c["n"], 1000)}}
    (pathlib.Path(__file__).parent / "power.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
