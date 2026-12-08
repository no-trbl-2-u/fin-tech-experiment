import json, os, sys, io, contextlib
sys.path.insert(0, os.path.dirname(__file__))
from common import tmpdir
sys.path.insert(0, "scripts")
import loop_idea as LI

def run(a):
    o, e = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
        rc = LI.main(a)
    return rc, (o.getvalue() + e.getvalue()).strip()[:150]

CAND = "# Candidates\n\n## Pending\n\n(empty - populated by expand)\n\n## Promoted\n\n### [x] old\n"
def idea(day, name="range_filter", **kw):
    d = {"date": day, "title": "Hold QQQ while range narrow", "strategy_name": name, "rule": "Hold QQQ while narrow.",
         "evidence": "9 of 12 days flat.", "source": None, "test": "Backtest QQQ from 2016.", "test_window_end": "2024-12-02",
         "symbols": ["QQQ"]}
    d.update(kw); return d

d = tmpdir(); c = os.path.join(d, "CANDIDATES.md"); open(c, "w").write(CAND); log = os.path.join(d, "log", "ideas.jsonl")
def go(day, **kw):
    p = os.path.join(d, "idea.json"); json.dump(idea(day, **kw), open(p, "w"))
    return run(["--idea", p, "--log", log, "--candidates", c, "--date", day])
print("file day0:", go("2027-01-04"))
print("same idea again:", go("2027-01-04"))
print("other idea day0:", go("2027-01-04", name="other_a"))
print("day+6:", go("2027-01-10", name="other_b"))
print("day+7:", go("2027-01-11", name="other_c"))
print("back-dated after day+7:", go("2027-01-05", name="other_d"))
print("holdout-window test date in text:", go("2027-01-20", name="other_e", test="Backtest QQQ through 2025-06-30."))
print("rule names 'hold-out':", go("2027-01-30", name="other_f", rule="Use the hold-out sample."))
txt = open(c).read(); print("---candidates---"); print(txt)
print("---log---"); print(open(log).read())
