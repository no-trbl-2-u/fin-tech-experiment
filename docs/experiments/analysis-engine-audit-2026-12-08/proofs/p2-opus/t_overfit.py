"""Overfit section: hand-checked DSR, current mark on a change day, candidate composition, effective N."""
import math, random, statistics, sys, json, os, tempfile
from statistics import NormalDist
sys.path.insert(0, "scripts")
import loop_scorecard as sc
from engine import overfit, trials, loop_log
from t_basic import fwd, line, QQQ, WEEKLY, TREND, days

rng = random.Random(7)
N = 80
def curve(mu, sig, seed):
    r = random.Random(seed); e = [2000.0]
    for _ in range(N - 1):
        e.append(round(e[-1] * (1 + r.gauss(mu, sig)), 2))
    return e
bench = curve(0.0004, 0.01, 1)
A = curve(0.0025, 0.01, 22)   # challenger
B = curve(0.0003, 0.012, 3)
C = curve(0.0, 0.011, 4)

# --- 1. independent DSR (Bailey & LdP 2014, eq. with non-excess kurtosis)
def rets(e): return [e[i] / e[i - 1] - 1 for i in range(1, len(e))]
def indep_dsr(r, trial_rs, n):
    def sr(x): return statistics.mean(x) / statistics.stdev(x)
    v = statistics.variance([sr(x) for x in trial_rs])
    g = 0.5772156649015329; nd = NormalDist()
    sr0 = math.sqrt(v) * ((1 - g) * nd.inv_cdf(1 - 1 / n) + g * nd.inv_cdf(1 - 1 / (n * math.e)))
    m = statistics.mean(r); T = len(r)
    m2 = sum((x - m) ** 2 for x in r) / T; m3 = sum((x - m) ** 3 for x in r) / T; m4 = sum((x - m) ** 4 for x in r) / T
    sk, ku = m3 / m2 ** 1.5, m4 / m2 ** 2
    s = sr(r)
    return nd.cdf((s - sr0) * math.sqrt(T - 1) / math.sqrt(1 - sk * s + (ku - 1) / 4 * s * s))
f = fwd([(QQQ, B), (WEEKLY, A), (TREND, C)], bench, current=0)
cnt = {"n": 200, "distinct": 40, "effective": 12, "cut": 0.7}
card = sc.score([line("2026-12-04", QQQ, QQQ, action="kept")], f, counted=cnt)
o = card["overfit"]
w = next(r for r in o["rules"] if r["label"] == "QQQ weekly 26")
print("scorecard DSR weekly at N=200:", w["dsr_at_n"], " independent:", round(indep_dsr(rets(A), [rets(B), rets(A), rets(C)], 200), 4))
print("scorecard sharpe_ann:", w["sharpe_ann"], " independent:", round(statistics.mean(rets(A)) / statistics.stdev(rets(A)) * math.sqrt(252), 4))
print("pbo", o["pbo"], o["pbo_blocks"])

# --- 2. change day: luck panel moves to the new rule, overfit 'current' stays on the old
last = f["last_date"]
card = sc.score([line(last, QQQ, WEEKLY)], f, counted=cnt)
print("luck rule:", card["luck"]["label"], "| baselines rule:", card["baselines"]["label"],
      "| overfit current:", [r["label"] for r in card["overfit"]["rules"] if r["current"]])

# --- 3. candidate composition: add near-copies of the challenger (as generated neighbours would be)
def near(e, seed, eps=0.0003):
    r = random.Random(seed); out = [e[0]]
    for i in range(1, len(e)):
        out.append(round(out[-1] * (e[i] / e[i - 1] + r.gauss(0, eps)), 2))
    return out
rules_small = [(QQQ, B), (WEEKLY, A), (TREND, C)]
extra = [({"symbol": "QQQ", "strategy": "trend_weekly", "weeks": w_}, near(A, 100 + w_)) for w_ in (20, 22, 24, 28, 30, 32)]
for name, rs in (("3 rules", rules_small), ("3 rules + 6 near-copies of challenger", rules_small + extra)):
    card = sc.score([], fwd(rs, bench, current=0), counted=cnt)
    w = next(r for r in card["overfit"]["rules"] if r["label"] == "QQQ weekly 26")
    print(f"{name}: challenger DSR at N=200 = {w['dsr_at_n']}")
# same through engine as evidence bar uses it
print("engine dsr_of small:", round(overfit.dsr_of(rets(A), [rets(B), rets(A), rets(C)], 200), 4),
      " with copies:", round(overfit.dsr_of(rets(A), [rets(B), rets(A), rets(C)] + [rets(e) for _, e in extra], 200), 4))

# --- 4. effective N: forward lines keep their first-day series; two identical rules stay 2 clusters
tmp = tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p2-opus")
reg = os.path.join(tmp, "trials.jsonl")
QQQV = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
day1 = fwd([(QQQ, A[:2]), (QQQV, A[:2])], bench[:2])
trials.append(reg, trials.from_forward(day1))
today = fwd([(QQQ, A), (QQQV, [round(x * 1.0, 2) for x in A])], bench)
print("registry first-seen then today:", loop_log.trial_counts(reg, trials.from_forward(today)))
print("fresh registry, today's lines only:", trials.counts(trials.from_forward(today)))
