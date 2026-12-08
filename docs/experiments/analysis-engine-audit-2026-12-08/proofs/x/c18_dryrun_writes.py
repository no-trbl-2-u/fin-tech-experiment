"""Candidate 18: a dry run writes ledger notes (peak note) and, on a halt, the latch file."""
from dailyh import *
import io, contextlib, glob
now = datetime.now(UTC); last = now.date() - timedelta(days=1)
while last.weekday() > 4: last -= timedelta(days=1)
def run(eq, extra, tmp):
    with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
        return go(extra, FakeTrading(equity=eq), FakeData(last), now, tmp)
tmp = tempfile.mkdtemp()
print("dry run at equity 100000 rc", run(100000.0, [], tmp))
print("dry run at equity 70000 (30% below the peak) rc", run(70000.0, [], tmp))
recs = list(Ledger(tmp + "/p/ledger.jsonl"))
print("ledger after two DRY runs:", [(r["kind"], r["payload"].get("msg")) for r in recs])
print("latch files after dry runs:", [os.path.basename(p) for p in glob.glob(tmp + "/p/*") ])
