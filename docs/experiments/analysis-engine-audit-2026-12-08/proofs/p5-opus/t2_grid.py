"""run_grid: holdout clamp via window.end, trial registry counting on reruns / changed args / crash."""
import io, json, math, sys, contextlib, shutil
from datetime import date, timedelta
from pathlib import Path
import yaml
sys.path.insert(0, "scripts")
import run_grid
from engine import trials, grid

S = Path("/tmp/engine-audit-proofs/p5-opus/t2"); shutil.rmtree(S, ignore_errors=True); S.mkdir()
def mk(path, drift, amp, per):
    d, rows, i = date(2019, 1, 2), ["date,open,high,low,close,volume"], 0
    while d <= date(2025, 3, 31):
        if d.weekday() < 5:
            c = 100 * (1 + drift * i) * (1 + amp * math.sin(i / per))
            rows.append(f"{d},{c:.4f},{c+1:.4f},{c-1:.4f},{c:.4f},1000"); i += 1
        d += timedelta(days=1)
    path.write_text("\n".join(rows) + "\n")
mk(S / "spy.csv", 0.0004, 0.05, 37); mk(S / "qqq.csv", 0.0006, 0.08, 23)
exp = S / "exp"; exp.mkdir()
(exp / "0901-x.md").write_text("- status: shakedown\n\ngrid size: 2\n")
costs = yaml.safe_load(open("config/costs.yaml"))
(S / "costs2.yaml").write_text(yaml.safe_dump({**costs, "slippage_bps": costs.get("slippage_bps", 1) * 50}))
def spec(name, end="2030-01-01", costs_file=None, hy=2):
    d = {"symbols": ["QQQ"], "csv": {"QQQ": str(S / "qqq.csv"), "SPY": str(S / "spy.csv")},
         "benchmark": {"symbol": "SPY", "csv": str(S / "spy.csv")},
         "window": {"start": "2019-06-03", "end": end}, "holdout_years": hy,
         "strategies": [{"name": "buyhold"}, {"name": "trend", "months": [6]}],
         "limits": "config/limits.yaml",
         "loss_bootstrap": {"n": 5}}
    if costs_file: d["costs"] = costs_file
    else: d["costs"] = "config/costs.yaml"
    p = S / name; p.write_text(yaml.safe_dump(d)); return str(p)
reg = str(S / "trials.jsonl")
def go(sp, out, extra=()):
    e, o = io.StringIO(), io.StringIO()
    with contextlib.redirect_stderr(e), contextlib.redirect_stdout(o):
        rc = run_grid.main(["--spec", sp, "--experiment", "0901", "--out", str(S / out),
                            "--experiments-dir", str(exp), "--trials", reg, *extra])
    return rc, (e.getvalue().strip().splitlines() or [""])[-1][:160], [l for l in o.getvalue().splitlines() if "registry" in l]
r = go(spec("a.yaml"), "g1.json"); print("run1 window.end 2030:", r)
g = json.loads((S / "g1.json").read_text())
print(" tuning_end", g["meta"]["tuning_end"], "result ends", {x["metrics"]["end"] for x in g["results"]})
r = go(spec("a.yaml"), "g2.json"); print("run2 identical rerun:", r)
r = go(spec("b.yaml", costs_file=str(S / "costs2.yaml")), "g3.json"); print("run3 same exp, costs x50 slippage:", r)
g3 = json.loads((S / "g3.json").read_text())
print("  run1 vs run3 trend6 total_return: %.4f vs %.4f" % (g["results"][1]["metrics"]["total_return"], g3["results"][1]["metrics"]["total_return"]))
r = go(spec("c.yaml", end="2025-06-01", hy=3), "g4.json"); print("run4 same exp, tuning end moved by holdout_years 3:", r)
g4 = json.loads((S / "g4.json").read_text()); print("  run4 tuning_end", g4["meta"]["tuning_end"])
print("registry counts:", trials.counts(trials.read(reg)))
# crash mid-grid: second combination raises
orig = grid.compare; n = {"c": 0}
def boom(*a, **k):
    n["c"] += 1
    if n["c"] == 3: raise RuntimeError("crash")
    return orig(*a, **k)
grid.compare = boom
(exp / "0902-y.md").write_text("- status: shakedown\ngrid size: 2\n")
try:
    e = io.StringIO()
    with contextlib.redirect_stderr(e), contextlib.redirect_stdout(io.StringIO()):
        run_grid.main(["--spec", spec("d.yaml"), "--experiment", "0902", "--out", str(S / "g5.json"),
                       "--experiments-dir", str(exp), "--trials", reg])
except RuntimeError as ex:
    print("crash mid-grid raised:", ex)
grid.compare = orig
print(" g5 written:", (S / "g5.json").exists(), "registry lines for 0902:", sum(1 for l in trials.read(reg) if l["run"] == "0902"))
