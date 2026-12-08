from datetime import date, datetime, timezone, timedelta
import os, tempfile
from engine.data import SessionClock, build_bar, ClockGate, load_bars_csv, DataError, validate_bars
from engine.strategies import TrendSMA, Context, BuyAndHold
from engine.backtest import run
from engine.metrics import compute
clk = SessionClock(use_calendar=False)
fails = []
def check(name, e, a):
    ok = e == a
    print(("PASS " if ok else "FAIL ") + f"{name}: expected={e!r} actual={a!r}")
    if not ok: fails.append(name)

# TrendSMA check at Apr month-end with is_month_end=True
mc = [10, 12, 11, 13]
mb = [build_bar("X", last, c, c, c, c, 1.0, clk) for last, c in zip(
    [date(2020,1,31), date(2020,2,28), date(2020,3,31), date(2020,4,30)], mc)]
check("TrendSMA Apr month-end (13 > avg 12 of Feb-Apr)", 1.0, TrendSMA("X", 3).target_weights(tuple(mb), Context(mb[-1].known_at, True))["X"])

# --- run(): fake broker records fills and what the strategy saw ---------------------
from engine.broker import Order
class FB:
    def __init__(self): self.cash_=1000.0; self.pos={}; self.open={}; self.marks={}; self.today=None; self.log=[]
    def begin_session(self, bar): self.today=bar.date; self.open[bar.symbol]=bar.open; self.marks[bar.symbol]=bar.open
    def submit(self, o):
        px=self.open[o.symbol]; self.log.append(("fill", self.today.isoformat(), o.side, round(o.qty,6), px, o.signal_date.isoformat()))
        q = o.qty if o.side=="buy" else -o.qty
        self.cash_ -= q*px; self.pos[o.symbol]=self.pos.get(o.symbol,0)+q
    def mark_close(self, bar): self.marks[bar.symbol]=bar.close
    def equity(self): return self.cash_ + sum(q*self.marks[s] for s,q in self.pos.items())
    def positions(self): return {s:q for s,q in self.pos.items() if q}
    def cash(self): return self.cash_
class L:
    def __init__(self): self.rows=[]
    def append(self,k,p): self.rows.append((k,p))

days=[date(2020,1,d) for d in (2,3,6,7)]
bars=[build_bar("A", d, 10+i, 10+i, 10+i, 10+i, 1.0, clk) for i,d in enumerate(days)]
seen=[]
class Spy:
    def target_weights(self, visible, ctx):
        seen.append((max(b.date for b in visible), ctx.is_month_end))
        return {"A": 1.0}
fb=FB(); run(Spy(), bars, fb, L(), days[0], days[-1])
check("buy decided at Jan 2 close fills at Jan 3 open (price 11)", ("fill","2020-01-03","buy",round(1000/(10*1.005),6),11,"2020-01-02"), fb.log[0] if False else ("fill", fb.log[0][1], fb.log[0][2], fb.log[0][3], fb.log[0][4], fb.log[0][5]) if False else fb.log[0][:1]+fb.log[0][1:2]+fb.log[0][2:3]+(fb.log[0][3],)+fb.log[0][4:])
check("strategy never saw a bar later than the current session", True, all(s <= d for (s,_), d in zip(seen, days)))

# --- crypto close timing ----------------------------------------------------------
cc = SessionClock(asset_class="crypto")
b = build_bar("BTC/USD", date(2020,1,2), 1,1,1,1,1.0, cc)
check("crypto bar known at 00:00 UTC next day", datetime(2020,1,3,tzinfo=timezone.utc), b.known_at)
# --- us_equity fallback close: EST vs EDT ----------------------------------------------
check("EST close 21:00 UTC", datetime(2020,1,2,21,tzinfo=timezone.utc), build_bar("S",date(2020,1,2),1,1,1,1,1.0,clk).known_at)
check("EDT close 20:00 UTC", datetime(2020,7,1,20,tzinfo=timezone.utc), build_bar("S",date(2020,7,1),1,1,1,1,1.0,clk).known_at)

# --- ClockGate boundary: a bar visible exactly at its known_at -------------------------
g = ClockGate(tuple(bars))
check("visible at exact known_at includes the bar", 1, len(g.visible(bars[0].known_at)))
check("visible one microsecond before excludes it", 0, len(g.visible(bars[0].known_at - timedelta(microseconds=1))))

# --- CSV loader: NaN, duplicate, unsorted, uppercase header -------------------------------
def csv_case(text, name):
    d = tempfile.mkdtemp(dir="/tmp/claude-0/s/565818455028/scratchpad/pilot-haiku")
    p = os.path.join(d, "x.csv")
    open(p, "w").write(text)
    try:
        out = load_bars_csv(p, clock=clk); return f"loaded {len(out)}"
    except DataError as e:
        return f"DataError: {e}"
hdr = "date,open,high,low,close,volume\n"
print("   csv nan close:", csv_case(hdr+"2020-01-02,1,1,1,nan,1\n", "nan"))
print("   csv duplicate date:", csv_case(hdr+"2020-01-02,1,1,1,1,1\n2020-01-02,1,1,1,1,1\n", "dup"))
print("   csv unsorted:", csv_case(hdr+"2020-01-03,1,1,1,1,1\n2020-01-02,1,1,1,1,1\n", "uns"))
print("   csv uppercase header:", csv_case("Date,open,high,low,close,volume\n2020-01-02,1,1,1,1,1\n", "upper"))
print("   csv negative volume:", csv_case(hdr+"2020-01-02,1,1,1,1,-1\n", "negvol"))
print("FAILS:", fails)
