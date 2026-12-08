"""run_backtest: holdout clamp + trial registry identity for backtests (synthetic only)."""
import io, json, math, sys, contextlib
from datetime import date, timedelta
from pathlib import Path
sys.path.insert(0, "scripts")
import run_backtest
from engine import trials

S = Path("/tmp/engine-audit-proofs/p5-opus/t1"); S.mkdir(exist_ok=True)
for p in S.glob("*"): p.unlink()
csv = S / "syn.csv"
d, rows, i = date(2018, 1, 2), ["date,open,high,low,close,volume"], 0
while d <= date(2025, 3, 31):
    if d.weekday() < 5:
        c = 100 * (1 + 0.0004 * i) * (1 + 0.05 * math.sin(i / 37))
        rows.append(f"{d},{c:.4f},{c+1:.4f},{c-1:.4f},{c:.4f},1000"); i += 1
    d += timedelta(days=1)
csv.write_text("\n".join(rows) + "\n")

def go(*args):
    err = io.StringIO(); out = io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
        rc = run_backtest.main(list(args))
    return rc, err.getvalue().strip()[:150], out.getvalue()

print("end past tuning end:", go("--csv", str(csv), "--strategy", "buyhold", "--start", "2019-01-02", "--end", "2024-12-03", "--out", str(S / "x.json"))[:2])
rc, e, o = go("--csv", str(csv), "--strategy", "buyhold", "--start", "2019-01-02", "--end", "2024-12-02", "--out", str(S / "0099-a.json"))
print("end 2024-12-02 rc", rc, "| first line:", o.splitlines()[0])
r = json.loads((S / "0099-a.json").read_text())
print("result end field:", r["end"], "data_sha keys:", list(r["data_sha256"]))
# months 6 vs months 10, same start, unregistered
for name, m in (("0099-m6.json", "6"), ("0099-m10.json", "10")):
    print(name, go("--csv", str(csv), "--strategy", "trend", "--months", m, "--start", "2019-01-02", "--end", "2024-06-28", "--out", str(S / name))[0])
a = json.loads((S / "0099-m6.json").read_text()); b = json.loads((S / "0099-m10.json").read_text())
print("total_return m6 %.6f m10 %.6f; 'months' in result file: %s" % (a["metrics"]["strategy"]["total_return"], b["metrics"]["strategy"]["total_return"], "months" in a))
L = trials.from_results_dir(str(S))
reg = S / "trials.jsonl"
added = trials.append(str(reg), L)
print("lines built:", len(L), "keys:", sorted({l["key"] for l in L}))
print("lines added to registry:", len(added), "counts:", trials.counts(trials.read(str(reg))))
# changed capital / costs, same start -> identity
print("identities equal (m6 vs m10):", trials.identity(trials.from_backtest(a)[0]) == trials.identity(trials.from_backtest(b)[0]))
