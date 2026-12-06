"""Views for experiments 0021 and 0022 (plan/18 chunk 18.11): what each change alone did to the 0015/0016 verdicts.

Not attempts: the same settings on the same data, each change switched on one at a time, to read how the verdict
moved. No Monte Carlo. Nothing after 2015-12-31 is scored and nothing after 2024-12-02 is loaded (the grid clamps).

  python results/analysis-long-history-rerun-2026-12-06/views.py   # from the repo root; writes views.json beside it
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import yaml  # noqa: E402

from engine.grid import load_spec, run_grid  # noqa: E402

KEEP = ("total_return", "cagr", "max_drawdown", "benchmark_total_return", "benchmark_cagr", "benchmark_max_drawdown",
        "dd_ratio", "cvar_ratio", "return_ok", "drawdown_ok", "cvar_ok", "gate_pass", "after_tax_total_return",
        "trades", "start", "end", "cash_interest")


def sharpe(values):
    """Annualised Sharpe from weekly points (zero risk-free rate, sqrt(52)); the grid keeps weekly curves only."""
    r = [b / a - 1 for a, b in zip(values, values[1:])]
    mean = sum(r) / len(r)
    sd = (sum((x - mean) ** 2 for x in r) / (len(r) - 1)) ** 0.5
    return mean / sd * 52 ** 0.5 if sd > 0 else None


def run(path, **change):
    raw = yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))
    raw.pop("montecarlo", None)
    for k, v in change.items():
        if v is None:
            raw.pop(k, None)
        else:
            raw[k] = v
    res = run_grid(load_spec(raw, root=ROOT), keep_curves=True)
    out = {}
    for r in res["results"]:
        c = r["combo"]
        name = (c["strategy"] + (f"{c['weeks']}" if "weeks" in c else "")
                + (f"+vt{round(c['vol_target'] * 100)}" if "vol_target" in c else ""))
        m = r["metrics"]
        curve = r.pop("curve")
        out[f"{c['symbol']} {name}"] = {k: m.get(k) for k in KEEP} | {
            "two_limb_pass": bool(m["return_ok"] and m["drawdown_ok"]), "stressed_2x": r["stressed"],
            "sharpe_weekly": sharpe([p[1] for p in curve]), "benchmark_sharpe_weekly": sharpe([p[2] for p in curve])}
    return out


A = "docs/checkins/2026-12-06a-grid.yaml"
B = "docs/checkins/2026-12-06b-grid.yaml"
OLD_BENCH = {"symbol": "SPY", "csv": "data/long/us_market_daily.csv"}
views = {
    "0021 as registered (docs/checkins/2026-12-06a-grid.yaml)": run(A),
    "0022 as registered (docs/checkins/2026-12-06b-grid.yaml)": run(B),
    "0015 basis, window 1926-07-01, no cash rate (0015 on today's engine)":
        run(A, window={"start": "1926-07-01", "end": "2017-12-31"}, cash_rate=None),
    "warmup only: window 1927-07-01, no cash rate": run(A, cash_rate=None),
    "cash rate only: window 1926-07-01, cash at RF": run(A, window={"start": "1926-07-01", "end": "2017-12-31"}),
    "0016 basis (price NDX vs total-return CRSP), window 1986-01-02, no cash rate (0016 on today's engine)":
        run(B, benchmark=OLD_BENCH, window={"start": "1986-01-02", "end": "2017-12-31"}, cash_rate=None),
    "0016 basis + warmup: window 1987-01-02, no cash rate": run(B, benchmark=OLD_BENCH, cash_rate=None),
    "0016 basis + warmup + cash at RF (only the benchmark differs from 0022)": run(B, benchmark=OLD_BENCH),
    "0022 basis (both price) + warmup, no cash rate": run(B, cash_rate=None),
}
(Path(__file__).parent / "views.json").write_text(json.dumps(views, indent=1, sort_keys=True), encoding="utf-8")
print(json.dumps(views, indent=1, sort_keys=True))
