import sys, shutil, io, contextlib, os
sys.path.insert(0, "scripts")
from common import *
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace as NS
shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
import fetch_bars
from engine import fetch, data
class Client:
    def __init__(s, bars): s.bars=bars
    def get_stock_bars(s, req): return NS(data={"SPY": s.bars})
    get_crypto_bars = get_stock_bars
def bar(ts, c=100.0): return NS(timestamp=ts, open=c, high=c+1, low=c-1, close=c, volume=1000)
def run(bars, start, end, out, **kw):
    err=io.StringIO(); o=io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(o):
        rc = fetch_bars.main(["--start",start,"--end",end,"--out",out]+kw.get("extra",[]), client=Client(bars), request_builder=lambda *a: None)
    return rc, err.getvalue().strip(), o.getvalue().strip()
utc = timezone.utc
# 1 truncated: ask 2024-01-01..2024-12-02 but client returns only through 2024-03-01
days = list(weekdays(date(2024,1,2), date(2024,3,1)))
bars = [bar(datetime(d.year,d.month,d.day,5,0,tzinfo=utc), 100+i) for i,d in enumerate(days)]
print("1 truncated:", run(bars,"2024-01-01","2024-12-02",f"{W}/t1.csv"))
# 2 missing sessions mid-file
days2 = [d for d in weekdays(date(2024,1,2), date(2024,3,29)) if not (date(2024,2,5)<=d<=date(2024,2,16))]
bars2 = [bar(datetime(d.year,d.month,d.day,5,0,tzinfo=utc), 100+i) for i,d in enumerate(days2)]
print("2 gap:", run(bars2,"2024-01-01","2024-03-29",f"{W}/t2.csv")[0])
b = data.load_tuning_bars(f"{W}/t2.csv"); print("  load ok, bars", len(b), "missing 10 sessions undetected")
# 3 time zone: timestamps at 00:00 UTC (some feeds) -> NY date shifts back a day
bars3 = [bar(datetime(d.year,d.month,d.day,0,0,tzinfo=utc), 100+i) for i,d in enumerate(weekdays(date(2024,1,2), date(2024,1,12)))]
rc = run(bars3,"2024-01-01","2024-01-12",f"{W}/t3.csv"); print("3 tz00utc rc", rc[0], rc[1][:100])
# 4 partial last bar: today's bar
today = date(2026,12,8)
bars4 = [bar(datetime(d.year,d.month,d.day,5,0,tzinfo=utc),100+i) for i,d in enumerate(weekdays(date(2026,12,1), today))]
rc = run(bars4,"2026-12-01","2026-12-08",f"{W}/t4.csv"); print("4 incl today's (partial) bar:", rc[0], rc[2][:90])
# 5 DST: summer timestamp 04:00 UTC -> NY date correct
bars5=[bar(datetime(2024,7,1,4,0,tzinfo=utc)), bar(datetime(2024,7,2,4,0,tzinfo=utc))]
fetch_bars.main(["--start","2024-07-01","--end","2024-07-02","--out",f"{W}/t5.csv"], client=Client(bars5), request_builder=lambda *a:None)
print("5", open(f"{W}/t5.csv").read().split()[1:])
# 6 duplicates after tz conversion: two bars same NY date
bars6=[bar(datetime(2024,7,1,4,0,tzinfo=utc)), bar(datetime(2024,7,1,20,0,tzinfo=utc))]
print("6 dup:", run(bars6,"2024-07-01","2024-07-02",f"{W}/t6.csv")[:2])
# 7 high<low or open outside range
badbars=[NS(timestamp=datetime(2024,7,1,4,tzinfo=utc), open=100, high=90, low=110, close=100, volume=1)]
print("7 high<low:", run(badbars,"2024-07-01","2024-07-02",f"{W}/t7.csv")[:2])
# 8 adjustment flag recorded but later readers ignore it
import json; print("8 meta", json.load(open(f"{W}/t5.meta.json"))["adjustment"])
# 9 a bar dated outside requested range returned (extra days) is accepted?
bars9=[bar(datetime(2023,1,3,5,tzinfo=utc)), bar(datetime(2024,7,2,4,tzinfo=utc))]
print("9 out-of-range bar:", run(bars9,"2024-07-01","2024-07-02",f"{W}/t9.csv")[:2])
# 10 crypto: UTC date; partial today
