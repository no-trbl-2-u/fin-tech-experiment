import json, os, tempfile, threading
from engine import trials, loop_log
D = tempfile.mkdtemp()
W = ("2016-01-04", "2024-12-02")

print("== A. from_backtest drops --months (run_backtest stores no months)")
doc6 = {"symbol": "SPY", "strategy": "trend", "start": "2016-01-04", "end": "2024-11-29", "experiment": "0099",
        "metrics": {"strategy": {"total_return": 1.0}}}   # run with --months 6; run_backtest writes no 'months' key
l = trials.from_backtest(doc6, recorded="2026-12-08")[0]
print("key:", l["key"], " expected something with 6m; got default ->", "10m" in l["key"])
doc12 = dict(doc6, experiment=None); doc6n = dict(doc6, experiment=None, end="2024-06-28")
a = trials.from_backtest(doc12, recorded="2026-12-08") + trials.from_backtest(doc6n, recorded="2026-12-08")
print("two unregistered backtests (months 12 and months 6, same start, run None): new lines =",
      len(trials.new_lines([], a)), "expected 2")

print("== B. identity not normalised: same rule spelled 1 vs 1.0, default written out")
r1 = trials.line("forward", {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 1}, ("2026-12-03", "2026-12-04"), recorded="2026-12-08")
r2 = trials.line("forward", {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 1.0}, ("2026-12-03", "2026-12-05"), recorded="2026-12-08")
r3 = trials.line("forward", {"symbol": "QQQ", "strategy": "trend"}, ("2026-12-03", "2026-12-05"), recorded="2026-12-08")
r4 = trials.line("forward", {"symbol": "QQQ", "strategy": "trend", "months": 10}, ("2026-12-03", "2026-12-05"), recorded="2026-12-08")
print("keys equal:", r1["key"] == r2["key"], r3["key"] == r4["key"])
print("new lines:", len(trials.new_lines([], [r1, r2, r3, r4])), "(2 if identity normalised; n counts", trials.counts(trials.new_lines([], [r1, r2, r3, r4])), ")")

print("== C. forward lines never refreshed: series frozen at first day")
import random
random.seed(1)
base = [random.gauss(0, 0.01) for _ in range(40)]
days = [f"2026-12-{d:02d}" for d in range(3, 32)] + [f"2027-01-{d:02d}" for d in range(1, 13)]
def curve(n, scale):
    eq, out = 2000.0, [[days[0], 2000.0]]
    for i in range(n):
        eq *= 1 + base[i] * scale; out.append([days[i + 1], round(eq, 2)])
    return out
def fdoc(n):
    return {"forward_start": "2026-12-03", "costs_used": None, "results": [
        {"rule": {"symbol": "QQQ", "strategy": "buyhold"}, "curve": curve(n, 1.0)},
        {"rule": {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}, "curve": curve(n, 0.5)}]}
p = os.path.join(D, "trials.jsonl")
trials.append(p, trials.from_forward(fdoc(2), recorded="2026-12-05"))
added = trials.append(p, trials.from_forward(fdoc(35), recorded="2026-12-30"))
print("day-30 lines added:", len(added), "; stored series len:", [len(x["returns"]) for x in trials.read(p)])
print("counts from file:", trials.counts(trials.read(p)), "expected effective 1 (the two series are perfectly correlated)")
print("trial_counts with pending:", loop_log.trial_counts(p, trials.from_forward(fdoc(35))))
print("fresh registry, day 30 only:", trials.counts(trials.from_forward(fdoc(35))))

print("== D. concurrent append: read-then-append without a lock")
p2 = os.path.join(D, "race.jsonl")
orig = trials.read; bar = threading.Barrier(2)
def slow_read(path):
    r = orig(path); bar.wait(); return r
trials.read = slow_read
ln = trials.line("grid", {"symbol": "QQQ", "strategy": "buyhold"}, W, run="0099", recorded="2026-12-08")
ts = [threading.Thread(target=trials.append, args=(p2, [ln])) for _ in range(2)]
[t.start() for t in ts]; [t.join() for t in ts]
trials.read = orig
rows = trials.read(p2)
print("lines with one identity:", len(rows), "expected 1; counts:", trials.counts(rows))
