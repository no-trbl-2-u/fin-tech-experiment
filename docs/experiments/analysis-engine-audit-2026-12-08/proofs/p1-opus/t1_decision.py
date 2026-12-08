import json, os, sys, io, contextlib
sys.path.insert(0, os.path.dirname(__file__))
from common import *
sys.path.insert(0, "scripts")
import loop_decision as LD

def run(args):
    err, out = io.StringIO(), io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
        rc = LD.main(args)
    return rc, out.getvalue().strip(), err.getvalue().strip()

def setup(fw):
    d = tmpdir()
    fp = os.path.join(d, "fwd.json"); json.dump(fw, open(fp, "w"))
    empty = os.path.join(d, "results"); os.makedirs(empty)
    return d, fp, empty

def base(d, fp, empty, day, before, after, extra=()):
    return ["--log", os.path.join(d, "decisions.jsonl"), "--date", day, "--before", before, "--after", after,
            "--reason", "x", "--forward", fp, "--trials", os.path.join(d, "trials.jsonl"), "--results-dir", empty, *extra]

# --- T0 sanity: strong challenger passes the bar
fw, ds = forward()
d, fp, empty = setup(fw)
b = rules_file(os.path.join(d, "b.yaml"), CUR); a = rules_file(os.path.join(d, "a.yaml"), CH)
print("T0 strong challenger:", run(base(d, fp, empty, "2027-03-31", b, a))[:2])

# --- T0b sanity: weak challenger (59 sessions) refused
fw, ds = forward(ch_curve_n=59)
d, fp, empty = setup(fw)
b = rules_file(os.path.join(d, "b.yaml"), CUR); a = rules_file(os.path.join(d, "a.yaml"), CH)
rc, o, e = run(base(d, fp, empty, "2027-03-31", b, a))
print("T0b 59-session challenger:", rc, e[:160])

# --- T1: second run on a day that already has a line: a change the bar refuses gets exit 10, no refusal
fw, ds = forward(ch_curve_n=5, ch_drift=-0.01)          # hopeless challenger: 5 sessions, losing
d, fp, empty = setup(fw)
b = rules_file(os.path.join(d, "b.yaml"), CUR); a = rules_file(os.path.join(d, "a.yaml"), CH)
print("T1 first run (kept):", run(base(d, fp, empty, "2027-03-31", b, b))[:2])
rc, o, e = run(base(d, fp, empty, "2027-03-31", b, a))
print("T1 second run same day, change that fails every limb:", rc, "|", o, "|", e)

# --- T2: no continuity check. Day 1 kept QQQ; day 2 before=after=SPY trend (rule swapped by hand / refused change not restored)
fw, ds = forward(ch_curve_n=5, ch_drift=-0.01)
d, fp, empty = setup(fw)
q = rules_file(os.path.join(d, "q.yaml"), CUR); s = rules_file(os.path.join(d, "s.yaml"), CH)
print("T2 day1 kept QQQ:", run(base(d, fp, empty, "2027-03-30", q, q))[:2])
print("T2 day1 refused change to SPY:", run(base(d, fp, empty, "2027-03-31", q, s))[0])
rc, o, e = run(base(d, fp, empty, "2027-04-01", s, s))
print("T2 day2 kept with SPY as before and after:", rc, "|", o, "|", e)
lines = [json.loads(l) for l in open(os.path.join(d, "decisions.jsonl"))]
print("T2 log:", [(l["date"], l["action"], l["rule_before"]["symbol"], l["rule_after"]["symbol"], "evidence" in l) for l in lines])

# --- T3: fragile null (behind SPY at base costs per forward_sim) passes not_fragile
fw, ds = forward(ch_fragile=None)
d, fp, empty = setup(fw)
b = rules_file(os.path.join(d, "b.yaml"), CUR); a = rules_file(os.path.join(d, "a.yaml"), CH)
rc, o, e = run(base(d, fp, empty, "2027-03-31", b, a))
line = json.loads(open(os.path.join(d, "decisions.jsonl")).read().splitlines()[-1]) if rc == 0 else None
print("T3 fragile null:", rc, o.splitlines()[-1] if o else e, "| not_fragile limb:", line and line["evidence"]["limbs"]["not_fragile"])
# compare: fragile key missing
fw, ds = forward(include_fragile=False)
d, fp, empty = setup(fw)
b = rules_file(os.path.join(d, "b.yaml"), CUR); a = rules_file(os.path.join(d, "a.yaml"), CH)
rc, o, e = run(base(d, fp, empty, "2027-03-31", b, a))
print("T3b fragile key missing:", rc, e[:200])
