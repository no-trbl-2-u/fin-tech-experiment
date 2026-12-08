import json, os, sys, tempfile, io, contextlib
from datetime import date, timedelta
sys.path.insert(0, "/home/user/fin-tech-experiment/scripts")
import loop_archive as la, loop_generate as lg
from engine import archive as arc, generator as gen, loop_log

D = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(__file__)))
def curve(n, end):
    d0 = date(2026, 12, 3)
    return [[(d0 + timedelta(i)).isoformat(), 2000 + (end - 2000) * i / (n - 1)] for i in range(n)]
rif = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
g1 = {"symbol": "SPY", "strategy": "trend", "months": 7}
g2 = {"symbol": "QQQ", "strategy": "trend", "months": 9}
def setup(n):
    open(f"{D}/rules.yaml", "w").write("symbol: QQQ\nstrategy: buyhold\nvol_target: 0.15\nset_on: 2026-12-03\nset_by: owner\nreason: x\n")
    open(f"{D}/generated.yaml", "w").write("# c1\n# c2\n# c3\n- {symbol: SPY, strategy: trend, months: 7}  # trailing\n- {symbol: QQQ, strategy: trend, months: 9}\n")
    fw = {"results": [{"rule": rif, "total_return": 0.05, "curve": curve(n, 2100)},
                      {"rule": g1, "total_return": 0.01, "curve": curve(n, 2020)},
                      {"rule": g2, "total_return": 0.05, "curve": curve(n, 2100)},
                      {"rule": None, "kind": "ai_trader"}]}
    json.dump(fw, open(f"{D}/fw.json", "w"))
    if os.path.exists(f"{D}/arch.yaml"): os.remove(f"{D}/arch.yaml")
def run(extra=()):
    out = io.StringIO(); err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = la.main(["--forward", f"{D}/fw.json", "--rules", f"{D}/rules.yaml", "--generated", f"{D}/generated.yaml",
                      "--archive", f"{D}/arch.yaml", "--date", "2027-02-01", *extra])
    return rc, out.getvalue(), err.getvalue()
setup(39); print("39 sessions:", run()[0])
setup(40); rc, o, e = run(); print("40 sessions:", rc); print(o)
print("generated now:", repr(open(f"{D}/generated.yaml").read()))
print("archive:", open(f"{D}/arch.yaml").read())
# generator never re-proposes it
_, archived = lg.read_rules("archive", f"{D}/arch.yaml", missing_ok=True, archive=True)
props = [{"symbol": "SPY", "strategy": "trend", "months": 7}, {"strategy": "trend", "months": 7.0, "symbol": "SPY"}, g2]
print("fresh after archive:", gen.fresh(props, [], [], [], archived))
# failure path: generated write fails -> archive restored
setup(40); open(f"{D}/arch.yaml", "w").write("# pre\n- {symbol: SPY, strategy: buyhold, archived_on: '2027-01-01', reason: r, sessions: 40, return: 0.0, rule_in_force_return: 0.1}\n")
before = open(f"{D}/arch.yaml","rb").read()
real = la._write_new
def bad(path, data):
    if str(path).endswith("generated.yaml"): raise OSError("disk")
    return real(path, data)
la._write_new = bad
print("fail path rc:", run()[0], "archive restored:", open(f"{D}/arch.yaml","rb").read() == before)
la._write_new = real
