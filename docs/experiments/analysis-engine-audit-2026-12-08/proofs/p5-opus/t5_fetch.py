"""fetch_bars with a fake client: truncated paging, gaps, partial last bar, tz, adjustment basis."""
import io, json, sys, contextlib, shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0, "scripts")
import fetch_bars
from engine import fetch, data
S = Path("/tmp/engine-audit-proofs/p5-opus/t5"); shutil.rmtree(S, ignore_errors=True); S.mkdir()
def bar(ts, c): return NS(timestamp=ts, open=c, high=c + 1, low=c - 1, close=c, volume=100)
class Fake:
    def __init__(self, bars): self.bars, self.reqs = bars, []
    def get_stock_bars(self, req): self.reqs.append(req); return {"SPY": self.bars}
    def get_crypto_bars(self, req): self.reqs.append(req); return {"BTC/USD": self.bars}
def days(a, b):
    out, d = [], a
    while d <= b:
        if d.weekday() < 5: out.append(d)
        d += timedelta(days=1)
    return out
def run(args, client):
    o, e = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
        rc = fetch_bars.main(args, client=client, request_builder=lambda *a: a)
    return rc, (o.getvalue() + e.getvalue()).strip().splitlines()[0]
NYOFF = lambda d: datetime(d.year, d.month, d.day, 5, tzinfo=timezone.utc)
# 1. paging cut short: asked 2024-01-02..2024-06-28, client returns only January
bs = [bar(NYOFF(d), 100 + i) for i, d in enumerate(days(date(2024, 1, 2), date(2024, 1, 31)))]
print("1 truncated:", run(["--start", "2024-01-02", "--end", "2024-06-28", "--out", str(S / "a.csv")], Fake(bs)))
print("  loader accepts:", len(data.load_bars_csv(S / "a.csv")), "bars; last", data.load_bars_csv(S / "a.csv")[-1].date)
# 2. missing sessions in the middle (a week gone)
ds = [d for d in days(date(2024, 2, 1), date(2024, 3, 29)) if not date(2024, 3, 4) <= d <= date(2024, 3, 8)]
print("2 gap:", run(["--start", "2024-02-01", "--end", "2024-03-29", "--out", str(S / "b.csv")], Fake([bar(NYOFF(d), 100) for d in ds])))
# 3. bar stamped 00:00 UTC (if a feed stamped at UTC midnight) -> NY date shifts back a day
b3 = [bar(datetime(2024, 3, 4, 0, tzinfo=timezone.utc), 100), bar(datetime(2024, 3, 5, 0, tzinfo=timezone.utc), 101)]
run(["--start", "2024-03-04", "--end", "2024-03-05", "--out", str(S / "c.csv")], Fake(b3))
print("3 midnight-UTC stamps -> dates", (S / "c.csv").read_text().split()[1:3])
# 4. partial last bar: today's bar returned mid-session (end=today)
today = date.today()
b4 = [bar(NYOFF(today - timedelta(days=1)), 100), bar(datetime.now(timezone.utc), 50)]
print("4 partial today:", run(["--start", str(today - timedelta(days=1)), "--end", str(today), "--out", str(S / "d.csv")], Fake(b4)))
# 5. adjustment basis: compare an 'all' file with a 'raw' file -> compare_csv never reads the meta
fetch.write_bars([fetch.Row(date(2024, 3, 1), 100.0, 101.0, 99.0, 100.0, 1.0)], S / "e_all.csv", "SPY", "iex", "all")
fetch.write_bars([fetch.Row(date(2024, 3, 1), 100.0, 101.0, 99.0, 100.0, 1.0)], S / "e_raw.csv", "SPY", "iex", "raw")
print("5 all vs raw compare ok:", fetch.compare_csv(S / "e_all.csv", S / "e_raw.csv")["ok"])
# 6. duplicate NY date refused?
b6 = [bar(datetime(2024, 3, 4, 5, tzinfo=timezone.utc), 100), bar(datetime(2024, 3, 4, 20, tzinfo=timezone.utc), 100)]
print("6 duplicate:", run(["--start", "2024-03-04", "--end", "2024-03-04", "--out", str(S / "f.csv")], Fake(b6)))
# 7. bar outside the requested range returned by the client
b7 = [bar(NYOFF(date(2025, 1, 6)), 100)]
print("7 out-of-range bar:", run(["--start", "2024-03-04", "--end", "2024-03-05", "--out", str(S / "g.csv")], Fake(b7)))
