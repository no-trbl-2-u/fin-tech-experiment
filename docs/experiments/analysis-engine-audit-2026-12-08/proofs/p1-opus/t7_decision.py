import json, os, sys, io, contextlib
sys.path.insert(0, os.path.dirname(__file__))
from common import *
sys.path.insert(0, "scripts")
import loop_decision as LD
def run(args):
    err, out = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            rc = LD.main(args)
    except BaseException as e:
        return "uncaught " + type(e).__name__ + ": " + str(e)[:80], "", ""
    return rc, out.getvalue().strip(), err.getvalue().strip()
def args(d, fp, day, before, after):
    empty = os.path.join(d, "results"); os.makedirs(empty, exist_ok=True)
    return ["--log", os.path.join(d, "decisions.jsonl"), "--date", day, "--before", before, "--after", after,
            "--reason", "x", "--forward", fp, "--trials", os.path.join(d, "trials.jsonl"), "--results-dir", empty]
# T8: corrupt decisions file: the change is never put to the bar; message is the corrupt-line one
fw, ds = forward(ch_curve_n=3, ch_drift=-0.02)
d = tmpdir(); fp = os.path.join(d, "fwd.json"); json.dump(fw, open(fp, "w"))
open(os.path.join(d, "decisions.jsonl"), "w").write('{"date": "2027-03-30"}\n')
b = rules_file(os.path.join(d, "b.yaml"), CUR); a = rules_file(os.path.join(d, "a.yaml"), CH)
rc, o, e = run(args(d, fp, "2027-03-31", b, a))
print("T8 corrupt log + failing change:", rc, e)
# T9: forward curve with a null equity point for the challenger
fw, ds = forward()
fw["results"][1]["curve"][5][1] = None
d = tmpdir(); fp = os.path.join(d, "fwd.json"); json.dump(fw, open(fp, "w"))
b = rules_file(os.path.join(d, "b.yaml"), CUR); a = rules_file(os.path.join(d, "a.yaml"), CH)
print("T9 null equity in challenger curve:", run(args(d, fp, "2027-03-31", b, a))[0])
