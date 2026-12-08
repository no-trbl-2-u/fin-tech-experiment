import sys, json, io, contextlib
sys.path.insert(0, "scripts")
from common import *
import run_backtest
import shutil as _sh; _sh.rmtree(W, ignore_errors=True)
csvp = f"{W}/spy.csv"; make_csv(csvp)
def go(args):
    err = io.StringIO(); out = io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
        rc = run_backtest.main(args)
    return rc, err.getvalue().strip(), out.getvalue()
n = [0]
def outp():
    n[0]+=1; return f"{W}/bt{n[0]}.json"
# 1 end past tuning
print("end 2025-01-31:", go(["--csv",csvp,"--strategy","buyhold","--start","2023-01-03","--end","2025-01-31","--out",outp()])[:2])
# 2 end exactly tuning, file has later rows
o = outp(); rc,e,s = go(["--csv",csvp,"--strategy","trend","--start","2023-01-03","--end","2024-12-02","--out",o,"--months","3"])
r = json.load(open(o)); print("rc",rc,"result end", r["end"], "metrics keys", list(r["metrics"]["strategy"].keys())[:6])
print(s.splitlines()[0])
# 3 start after tuning end but end>?
print("start>end:", go(["--csv",csvp,"--strategy","buyhold","--start","2024-12-10","--end","2024-12-02","--out",outp()])[:2])
# 4 start late: start after the last bar of tuning (e.g. 2024-12-02) -> single day
# 5 result doc has months?
o=outp(); go(["--csv",csvp,"--strategy","trend","--start","2023-01-03","--end","2024-06-28","--out",o,"--months","3"])
r=json.load(open(o)); print("has months key:", "months" in r, "weeks" in r)
# 6 sealed dir path
import shutil, os
os.makedirs(f"{W}/data/sealed", exist_ok=True); shutil.copy(csvp, f"{W}/data/sealed/x.csv")
try: print(go(["--csv",f"{W}/data/sealed/x.csv","--strategy","buyhold","--start","2023-01-03","--end","2024-06-28","--out",outp()])[:2])
except Exception as ex: print("sealed ->", type(ex).__name__, str(ex)[:80])
