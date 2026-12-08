"""Candidate 15: the repeat guard keys on the UTC date. Fake clock: ledger and adapter timestamps are patched."""
from dailyh import *
import io, contextlib
import engine.ledger as EL, engine.alpaca_adapter as EA
class Clock:
    now_val = None
class FakeDT(datetime):
    @classmethod
    def now(cls, tz=None): return Clock.now_val
EL.datetime = FakeDT; EA.datetime = FakeDT
def run(now, extra, trading, tmp):
    Clock.now_val = now
    err, out = io.StringIO(), io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
        rc = go(extra, trading, FakeData(now.date() - timedelta(days=1)), now, tmp)
    return rc, err.getvalue().strip()
# A: Friday 2026-12-04 23:43 run, a second run for the same signal at 00:05 UTC Saturday (a late cron start or a rerun)
tmp = tempfile.mkdtemp(); t = FakeTrading(equity=2000.0)       # the fake never fills: the order stays pending, no position
r1 = run(datetime(2026, 12, 4, 23, 43, tzinfo=UTC), ["--submit"], t, tmp)
r2 = run(datetime(2026, 12, 5, 0, 5, tzinfo=UTC), ["--submit"], t, tmp)
print("A: run 23:43 UTC rc", r1[0], "| run 00:05 UTC next date rc", r2[0], "| orders sent in total:", len(t.submitted))
# B: a scheduled run that starts at 00:10 UTC, then the evening run of the same UTC date
tmp = tempfile.mkdtemp(); t = FakeTrading(equity=2000.0)
r1 = run(datetime(2026, 12, 8, 0, 10, tzinfo=UTC), ["--submit"], t, tmp)
r2 = run(datetime(2026, 12, 8, 23, 43, tzinfo=UTC), ["--submit"], t, tmp)
print("B: run 00:10 UTC rc", r1[0], "| evening run 23:43 UTC same date rc", r2[0], "orders sent", len(t.submitted), "|", r2[1])
