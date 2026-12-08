import json, os, sys, io, contextlib, copy
sys.path.insert(0, os.path.dirname(__file__))
from common import *
sys.path.insert(0, "scripts")
import loop_decision as LD
from engine import trials, overfit

def run(args):
    err, out = io.StringIO(), io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
        rc = LD.main(args)
    return rc, out.getvalue().strip(), err.getvalue().strip()

def args(d, fp, day, before, after):
    empty = os.path.join(d, "results"); os.makedirs(empty, exist_ok=True)
    return ["--log", os.path.join(d, "decisions.jsonl"), "--date", day, "--before", before, "--after", after,
            "--reason", "x", "--forward", fp, "--trials", os.path.join(d, "trials.jsonl"), "--results-dir", empty]

# --- T4: challenger added to the candidates only yesterday; forward_sim scores it from FORWARD_START,
#         so today's file holds 80 sessions of it. Registry: 79 earlier days of forward lines without it.
fw, ds = forward()
d = tmpdir()
yesterday = copy.deepcopy(fw)
yesterday["results"] = [r for r in yesterday["results"] if r["rule"] != CH]
for k in ("benchmark_curve",):
    yesterday[k] = yesterday[k][:-1]
for r in yesterday["results"]:
    r["curve"] = r["curve"][:-1]
yesterday["last_date"] = ds[-2]; yesterday["days"] = 79
trials.append(os.path.join(d, "trials.jsonl"), trials.from_forward(yesterday, recorded=ds[-2]))
fp = os.path.join(d, "fwd.json"); json.dump(fw, open(fp, "w"))
b = rules_file(os.path.join(d, "b.yaml"), CUR); a = rules_file(os.path.join(d, "a.yaml"), CH)
rc, o, e = run(args(d, fp, "2027-03-31", b, a))
reg = trials.read(os.path.join(d, "trials.jsonl"))
first = [l["recorded"] for l in reg if l["key"] == trials.distinct_key(CH)]
line = json.loads(open(os.path.join(d, "decisions.jsonl")).read().splitlines()[-1])
print("T4 challenger first in registry today:", rc, "| challenger_sessions limb:", line["evidence"]["limbs"]["challenger_sessions"],
      "| registry first-recorded of challenger:", first)

# --- T5: stale forward file. Challenger led up to session 70, then collapsed. File from session 70 (stale by 10
#         sessions) passes; today's file (80 sessions) refuses on beats_shadow.
ds = dates(80)
ch = curve(ds[:70], 0.004, 0.002)
e = ch[-1][1]
for dd in ds[70:]:
    e *= 0.97; ch.append([dd, round(e, 4)])
def mk(n):
    f, _ = forward(n=80)
    f["benchmark_curve"] = f["benchmark_curve"][:n]; f["days"] = n; f["last_date"] = ds[n-1]
    for r in f["results"]:
        r["curve"] = (ch if r["rule"] == CH else r["curve"])[:n]
    f["shadow"]["curve"] = f["shadow"]["curve"][:n]
    return f
for n, label in ((70, "stale file (last_date %s)" % ds[69]), (80, "fresh file (last_date %s)" % ds[79])):
    d = tmpdir(); fp = os.path.join(d, "fwd.json"); json.dump(mk(n), open(fp, "w"))
    b = rules_file(os.path.join(d, "b.yaml"), CUR); a = rules_file(os.path.join(d, "a.yaml"), CH)
    rc, o, err = run(args(d, fp, ds[79], b, a))
    print("T5", label, "--date", ds[79], "->", rc, (o.splitlines()[-1] if rc == 0 else err[-170:]))

# --- T6: decisions file whose last line lacks its newline: registry is written, the line is not
fw, ds = forward(ch_curve_n=5)
d = tmpdir(); fp = os.path.join(d, "fwd.json"); json.dump(fw, open(fp, "w"))
b = rules_file(os.path.join(d, "b.yaml"), CUR)
run(args(d, fp, "2027-03-30", b, b))
log = os.path.join(d, "decisions.jsonl"); txt = open(log).read(); open(log, "w").write(txt.rstrip("\n"))
os.remove(os.path.join(d, "trials.jsonl"))
rc, o, err = run(args(d, fp, "2027-03-31", b, b))
print("T6 exit", rc, err[:120], "| registry lines now:", len(trials.read(os.path.join(d, "trials.jsonl"))) if os.path.exists(os.path.join(d, "trials.jsonl")) else 0)

# --- T7: DSR depends on the spread of the forward rules' Sharpes, not on N, when the rules are alike
fw, ds = forward()
rets = lambda c: [b / a - 1 for (_, a), (_, b) in zip(c, c[1:])]
chr_ = rets(fw["results"][1]["curve"])
alike = [chr_, [x * 0.98 for x in chr_], [x * 0.97 + 0.00001 for x in chr_]]
spread = [rets(r["curve"]) for r in fw["results"]]
for N in (3, 100, 10000):
    print("T7 N=%d: DSR with alike rules %.4f | with spread rules %s" % (N, overfit.dsr_of(chr_, alike, N),
          round(overfit.dsr_of(chr_, spread, N), 4)))
