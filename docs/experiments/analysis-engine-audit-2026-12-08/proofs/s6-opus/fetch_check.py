import json, os, tempfile
from datetime import date, datetime, timezone, timedelta
from types import SimpleNamespace as NS
from engine import fetch as F

SCR = "/tmp/engine-audit-proofs/s6-opus/out"
os.makedirs(SCR, exist_ok=True)

def bar(ts, c=100.0, v=1000):
    return NS(timestamp=ts, open=c, high=c + 1, low=c - 1, close=c, volume=v)

class Fake:
    def __init__(self, bars, sym="SPY"): self.bars, self.sym, self.req = bars, sym, None
    def get_stock_bars(self, req): self.req = req; return NS(data={self.sym: self.bars})
    def get_crypto_bars(self, req): self.req = req; return NS(data={self.sym: self.bars})

rb = lambda *a: a
U = timezone.utc

print("== tz: 2024-03-08 05:00Z (EST) and 2024-03-11 04:00Z (EDT) -> 03-08, 03-11")
rows = F.fetch_daily_bars("SPY", date(2024, 3, 1), date(2024, 3, 31), client=Fake(
    [bar(datetime(2024, 3, 8, 5, tzinfo=U)), bar(datetime(2024, 3, 11, 4, tzinfo=U))]), request_builder=rb)
print([r.date.isoformat() for r in rows])

print("== duplicate bar from repeated page -> expect FetchError")
try:
    F.fetch_daily_bars("SPY", date(2024, 3, 1), date(2024, 3, 31), client=Fake(
        [bar(datetime(2024, 3, 8, 5, tzinfo=U)), bar(datetime(2024, 3, 8, 5, tzinfo=U))]), request_builder=rb)
    print("NO ERROR")
except F.FetchError as e:
    print("FetchError:", e)

print("== bars outside [start,end] returned by client: start 2024-12-01 end 2024-12-02; client returns 11-29 and 12-03")
rows = F.fetch_daily_bars("SPY", date(2024, 12, 1), date(2024, 12, 2), client=Fake(
    [bar(datetime(2024, 11, 29, 5, tzinfo=U)), bar(datetime(2024, 12, 2, 5, tzinfo=U)),
     bar(datetime(2024, 12, 3, 5, tzinfo=U))]), request_builder=rb)
print("expected [2024-12-02]; got", [r.date.isoformat() for r in rows])

print("== real request builder bounds (needs alpaca-py?)")
try:
    req = F._alpaca_request("SPY", date(2024, 12, 2), date(2024, 12, 2), "iex", "all")
    print(req.start, req.end)
except Exception as e:
    print("alpaca-py not usable here:", type(e).__name__)

print("== write_bars then compare_csv; CSV with a duplicated date row vs single")
a = os.path.join(SCR, "a.csv"); b = os.path.join(SCR, "b.csv")
for p in (a, b, F.meta_path(a), F.meta_path(b)):
    if os.path.exists(p): os.remove(p)
rows = [F.Row(date(2024, 1, 2), 10.0, 11.0, 9.0, 10.5, 100.0), F.Row(date(2024, 1, 3), 10.5, 11.0, 9.0, 10.0, 100.0)]
meta = F.write_bars(rows, a, "SPY", "iex", "all")
print("meta", {k: meta[k] for k in ("first_date", "last_date", "row_count", "adjustment")})
with open(a) as f: txt = f.read()
with open(b, "w") as f: f.write(txt + "2024-01-03,99,99,99,99,1\n")
res = F.compare_csv(a, b)
print("b has a second, different 2024-01-03 row; expected ok=False; got ok=", res["ok"], res["mismatches"])
with open(b, "w") as f: f.write("date,open,high,low,close,volume\n2024-01-03,10.5,11,9,10,100\n2024-01-02,10,11,9,10.5,100\n")
res = F.compare_csv(a, b)
print("b out of order (not ascending) -> compare ok=", res["ok"])

print("== includes_dividends")
print({k: F.includes_dividends(k) for k in ("raw", "split", "dividend", "all", "ALL", None)})

print("== write_bars: second write refused, partial state?")
try:
    F.write_bars(rows, a, "SPY", "iex", "all")
except F.FetchError as e:
    print("refused:", e)
print("== write_bars with rows whose meta symbol mismatch nothing to check")

print("== forming bar: fetch at 2026-12-08 15:00Z (10:00 ET) with end=today; client returns today's partial bar")
c = Fake([bar(datetime(2026, 12, 7, 5, tzinfo=U)), bar(datetime(2026, 12, 8, 5, tzinfo=U), c=101.0, v=5)])
rows = F.fetch_daily_bars("SPY", date(2026, 12, 1), date(2026, 12, 8), client=c, request_builder=rb)
p = os.path.join(SCR, "forming.csv")
for q in (p, F.meta_path(p)):
    if os.path.exists(q): os.remove(q)
m = F.write_bars(rows, p, "SPY", "iex", "all", now=datetime(2026, 12, 8, 15, tzinfo=U))
print("stored last_date", m["last_date"], "fetched_at", m["fetched_at_utc"], "(no 'complete' flag in meta:", "complete" in m, ")")
from engine.data import load_bars_csv
bs = load_bars_csv(p, symbol="SPY")
print("load_bars_csv last bar", bs[-1].date, "known_at", bs[-1].known_at,
      "-> visible to a reader at 2026-12-08 22:00Z:", bs[-1].known_at <= datetime(2026, 12, 8, 22, tzinfo=U))
