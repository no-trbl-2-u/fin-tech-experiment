"""Candidate 16: a --submit refused by the repeat guard has already written a decision with dry_run false."""
from dailyh import *
import io, contextlib
now = datetime.now(UTC); last = now.date() - timedelta(days=1)
while last.weekday() > 4: last -= timedelta(days=1)
def run(extra, t, tmp):
    with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
        return go(extra, t, FakeData(last), now, tmp)
tmp = tempfile.mkdtemp(); t1 = FakeTrading(equity=2000.0); t2 = FakeTrading(equity=2000.0)
print("first submit rc", run(["--submit"], t1, tmp), "sent", len(t1.submitted))
print("second submit rc", run(["--submit"], t2, tmp), "sent", len(t2.submitted))
recs = list(Ledger(tmp + "/p/ledger.jsonl"))
dec = [r["payload"] for r in recs if r["kind"] == "decision"]
print("decision records:", [(d["dry_run"], len(d["intended_orders"])) for d in dec],
      "| orders:", sum(r["kind"] == "order" for r in recs), "| refused run left a dry_run=false decision with no order:", dec[-1]["dry_run"] is False)
