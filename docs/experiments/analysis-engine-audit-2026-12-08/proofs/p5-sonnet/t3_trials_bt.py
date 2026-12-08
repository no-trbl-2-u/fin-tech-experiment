import sys, json, io, contextlib, shutil
sys.path.insert(0, "scripts")
from common import *
shutil.rmtree(W, ignore_errors=True)
import run_backtest
from engine import trials
make_csv(f"{W}/spy.csv", date(2021,1,4), date(2024,12,31), seed=5)
os.makedirs(f"{W}/res", exist_ok=True)
def bt(out, **kw):
    a = ["--csv",f"{W}/spy.csv","--strategy","trend","--start","2022-01-03","--end","2024-06-28","--out",f"{W}/res/{out}.json"]
    for k,v in kw.items(): a += [f"--{k}", str(v)]
    with contextlib.redirect_stdout(io.StringIO()): rc = run_backtest.main(a)
    return rc
print(bt("a", months=3), bt("b", months=10), bt("c", months=6, capital=5000))
# name them like registered results
for n,k in (("a","0200-m3"),("b","0200-m10")): shutil.move(f"{W}/res/{n}.json", f"{W}/res/{k}.json")
docs = []
for k in ("0200-m3","0200-m10"):
    d = json.load(open(f"{W}/res/{k}.json")); docs.append(d)
    print(k, d["strategy"], d.get("experiment"), d["metrics"]["strategy"]["total_return"])
lines = sum((trials.from_backtest(d) for d in docs), [])
print("rules:", [l["rule"] for l in lines])
new = trials.new_lines([], lines)
print("distinct evaluations offered:", len(lines), "counted:", len(new))
# no experiment (UNREGISTERED), different months/capital
print("unregistered run ids:", json.load(open(f"{W}/res/c.json"))["experiment"])
