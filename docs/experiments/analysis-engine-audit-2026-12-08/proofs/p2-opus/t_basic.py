"""Edge cases for scripts/loop_scorecard.py on synthetic forward files."""
import json, math, os, subprocess, sys, tempfile, random, statistics
from datetime import date, timedelta
sys.path.insert(0, "scripts")
import loop_scorecard as sc

QQQ = {"symbol": "QQQ", "strategy": "buyhold"}
WEEKLY = {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}
TREND = {"symbol": "SPY", "strategy": "trend"}
SER = lambda s: {"symbol": s, "feed": "iex", "adjustment": "all", "dividends": True}


def days(n, start=date(2026, 12, 3)):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def fwd(curves, bench, current=0, ds=None):
    ds = ds or days(len(bench))
    res = []
    for i, (rule, eq) in enumerate(curves):
        res.append({"rule": rule, "curve": [[d, e] for d, e in zip(ds, eq)], "current": i == current})
    syms = {"SPY"} | {r["symbol"] for r, _ in curves}
    return {"forward_start": "2026-12-03", "last_date": ds[-1] if ds else None, "days": len(ds), "benchmark": "SPY",
            "benchmark_series": SER("SPY"), "series": {s: SER(s) for s in syms},
            "benchmark_curve": [[d, e] for d, e in zip(ds, bench)], "results": res}


def line(day, before, after, n=31, action="changed"):
    return {"date": day, "action": action, "rule_before": before, "rule_after": after, "reason": "x",
            "forward_days": 0, "attempt_count": n}


def show(title, v):
    print(f"--- {title}: {v}")

# 1. one forward day
f = fwd([(QQQ, [2000]), (WEEKLY, [2000])], [2000])
c = sc.score([], f)
show("1 day luck.forward_return", c["luck"]["forward_return"])
show("1 day baselines note", c["baselines"]["note"])

# 2. two forward days
f = fwd([(QQQ, [2000, 2010]), (WEEKLY, [2000, 1990])], [2000, 2005])
c = sc.score([line("2026-12-03", QQQ, WEEKLY)], f)
show("2 days change", {k: c["changes"][0][k] for k in ("status", "days_scored", "helped", "from_date", "to_date")})
show("2 days luck", {k: c["luck"][k] for k in ("forward_return", "verdict", "lead_days", "mean_daily_lead", "daily_lead_stdev")})

# 3. days 0 with a hand-made marked result with empty curve
f = {"forward_start": "2026-12-03", "last_date": None, "days": 0, "benchmark": "SPY",
     "results": [{"rule": QQQ, "curve": [], "current": True}]}
try:
    c = sc.score([], f)
    show("days0 marked", c["luck"]["forward_return"])
except Exception as e:
    show("days0 marked raised", f"{type(e).__name__}: {e}")

# 4. flat series 25 days
n = 25
f = fwd([(QQQ, [2000] * n), (WEEKLY, [2000] * n)], [2000] * n)
c = sc.score([line("2026-12-03", WEEKLY, QQQ)], f, counted={"n": 10, "distinct": 5, "effective": 3, "cut": 0.7})
show("flat luck", (c["luck"]["verdict"], c["luck"]["sentence"]))
show("flat overfit", [(r["label"], r["sharpe_ann"], r["dsr_at_n"]) for r in c["overfit"]["rules"]] + [c["overfit"]["pbo"]])

# 5. CLI: NaN, duplicate date, out of order, missing file
tmp = tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p2-opus")
def run(fobj_text, name):
    p = os.path.join(tmp, name + ".json")
    if fobj_text is not None:
        open(p, "w").write(fobj_text)
    r = subprocess.run([sys.executable, "scripts/loop_scorecard.py", "--decisions",
                        os.path.join(tmp, "none.jsonl"), "--forward", p, "--out", os.path.join(tmp, name + ".out")],
                       capture_output=True, text=True)
    show(f"CLI {name}", (r.returncode, r.stderr.strip()[-160:]))

base = fwd([(QQQ, [2000, 2010, 2020]), (WEEKLY, [2000, 1990, 1980])], [2000, 2005, 2010])
t = json.dumps(base)
nan = json.loads(t); nan["results"][0]["curve"][1][1] = float("nan"); run(json.dumps(nan), "nan")
dup = json.loads(t)
for k in ("benchmark_curve",):
    dup[k][2][0] = dup[k][1][0]
for r in dup["results"]:
    r["curve"][2][0] = r["curve"][1][0]
dup["last_date"] = dup["benchmark_curve"][-1][0]
run(json.dumps(dup), "dup")
ooo = json.loads(t)
ooo["benchmark_curve"] = [ooo["benchmark_curve"][i] for i in (0, 2, 1)]
run(json.dumps(ooo), "outoforder")
run(None, "missing")
# a rule curve with a day missing
gap = json.loads(t); del gap["results"][1]["curve"][1]; run(json.dumps(gap), "gap")
# days=0 marked (CLI) -> traceback?
run(json.dumps(f if False else {"forward_start": "2026-12-03", "last_date": None, "days": 0, "benchmark": "SPY",
     "results": [{"rule": QQQ, "curve": [], "current": True}]}), "days0")

# 6. change before forward start: forever not scored yet
f = fwd([(QQQ, [2000, 2010, 2020]), (WEEKLY, [2000, 1990, 1980])], [2000, 2005, 2010])
c = sc.score([line("2026-11-30", WEEKLY, QQQ)], f)
show("change before start", c["changes"][0]["status"])

# 7. hand check of returns, helped, beat
f = fwd([(QQQ, [2000, 2100, 2205, 2100]), (WEEKLY, [2000, 2000, 2200, 2310])], [2000, 2020, 2040, 2060])
c = sc.score([line("2026-12-04", QQQ, WEEKLY)], f)
ch = c["changes"][0]
show("returns", (ch["new_rule"]["return"], ch["old_rule"]["return"], ch["benchmark"]["return"], ch["helped"], ch["beat_benchmark"]))
print("expected", round(2310 / 2000 - 1, 6), round(2100 / 2100 - 1, 6), round(2060 / 2020 - 1, 6))
