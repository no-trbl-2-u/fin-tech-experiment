import tempfile, os, json
from datetime import date, datetime, timezone, timedelta
from types import SimpleNamespace as NS
from engine import fetch

def bar(ts, o=1.0,h=2.0,l=0.5,c=1.5,v=100):
    return NS(timestamp=ts,open=o,high=h,low=l,close=c,volume=v)
class C:
    def __init__(s, series): s.series=series; s.reqs=[]
    def get_stock_bars(s, req): s.reqs.append(req); return NS(data={"SPY":s.series})
    get_crypto_bars=get_stock_bars
rb=lambda *a: a
U=timezone.utc
# 1 timezone: EDT 04:00Z and EST 05:00Z
rows=fetch.fetch_daily_bars("SPY",date(2024,3,8),date(2024,3,12),client=C([bar(datetime(2024,3,8,5,tzinfo=U)),bar(datetime(2024,3,11,4,tzinfo=U))]),request_builder=rb)
print("tz dates",[r.date for r in rows],"expect 2024-03-08, 2024-03-11")
# 2 forming last bar kept
today=date(2026,12,8)
rows=fetch.fetch_daily_bars("SPY",today-timedelta(3),today,client=C([bar(datetime(2026,12,7,5,tzinfo=U)),bar(datetime(2026,12,8,5,tzinfo=U),c=1.1,v=5)]),request_builder=rb)
print("forming bar returned:",rows[-1].date,rows[-1].volume,"(expected: dropped or flagged)")
d=tempfile.mkdtemp()
fetch.write_bars(rows,d+"/x.csv","SPY","iex","all")
print(open(d+"/x.csv").read().splitlines()[-1]); print(json.load(open(d+"/x.meta.json"))["last_date"])
# 3 bar past tuning end written to file with no complaint
rows=fetch.fetch_daily_bars("SPY",date(2024,11,28),date(2024,12,10),client=C([bar(datetime(2024,12,2,5,tzinfo=U)),bar(datetime(2024,12,5,5,tzinfo=U))]),request_builder=rb)
fetch.write_bars(rows,d+"/y.csv","SPY","iex","all"); print("written past cut:",open(d+"/y.csv").read().splitlines()[-1])
# 4 OHLC incoherent / gaps accepted
bad=[bar(datetime(2024,3,8,5,tzinfo=U),o=100,h=1,l=50,c=200)]
try: print("accepted incoherent OHLC:",fetch.fetch_daily_bars("SPY",date(2024,3,1),date(2024,3,31),client=C(bad),request_builder=rb))
except Exception as e: print("rejected",e)
gap=[bar(datetime(2024,3,4,5,tzinfo=U)),bar(datetime(2024,3,28,5,tzinfo=U))]
print("gap accepted, n=",len(fetch.fetch_daily_bars("SPY",date(2024,3,1),date(2024,3,31),client=C(gap),request_builder=rb)),"(21 trading days missing, first bar 3-4 vs start 3-1 fine)")
late=[bar(datetime(2024,3,28,5,tzinfo=U))]
print("start-gap accepted first=",fetch.fetch_daily_bars("SPY",date(2016,1,1),date(2024,3,31),client=C(late),request_builder=rb)[0].date)
# 5 duplicate (page repeat)
dup=[bar(datetime(2024,3,8,5,tzinfo=U)),bar(datetime(2024,3,8,5,tzinfo=U))]
try: fetch.fetch_daily_bars("SPY",date(2024,3,1),date(2024,3,31),client=C(dup),request_builder=rb); print("dup accepted")
except Exception as e: print("dup rejected:",e)
# 6 overwrite=True: csv replaced, meta write fails -> stale meta
rows=fetch.fetch_daily_bars("SPY",date(2024,3,8),date(2024,3,12),client=C([bar(datetime(2024,3,8,5,tzinfo=U))]),request_builder=rb)
p=d+"/z.csv"; fetch.write_bars(rows,p,"SPY","iex","raw")
os.remove(d+"/z.meta.json"); os.mkdir(d+"/z.meta.json")
try: fetch.write_bars(rows,p,"SPY","iex","all",overwrite=True)
except Exception as e: print("meta write failed:",type(e).__name__)
print("csv replaced, no meta consistent; meta dir exists:", os.path.isdir(d+"/z.meta.json"))
# 7 number formatting
print(fetch._num(12345678901.5), fetch._num(1234.56789012345), fetch._num(123456789012345.0))
# 8 request end bound for stock: requires alpaca; show builder args
print("meta has hash?", "sha256" in json.load(open(d+"/x.meta.json")))
