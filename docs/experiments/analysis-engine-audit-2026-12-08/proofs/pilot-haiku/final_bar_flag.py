from datetime import date
from engine.data import SessionClock, build_bar
from engine.strategies import TrendSMA, Context
from engine.backtest import run
clk = SessionClock(use_calendar=False)
# Monthly closes Jan..Apr 2020, one bar per month-end day; the data ends on 2020-04-30 (a month-end).
ds = [date(2020,1,31), date(2020,2,28), date(2020,3,31), date(2020,4,30)]
cs = [10, 12, 11, 20]     # April is a strong month: TrendSMA(3) should be long at the Apr close
bars = [build_bar("X", d, c, c, c, c, 1.0, clk) for d, c in zip(ds, cs)]
class Rec:
    def __init__(self): self.t = []
    def target_weights(self, vis, ctx):
        r = TrendSMA("X", 3).target_weights(vis, ctx)
        self.t.append((vis[-1].date, ctx.is_month_end, r["X"]))
        return r
class L:
    def append(self, k, p): pass
rec = Rec()
run(rec, bars, type("B", (), {"begin_session": lambda s, b: None, "submit": lambda s, o: None,
                             "mark_close": lambda s, b: None, "equity": lambda s: 1.0,
                             "positions": lambda s: {}, "cash": lambda s: 1.0})(), L(), ds[0], ds[-1])
print("last session (2020-04-30) seen: (date, is_month_end, weight) =", rec.t[-1])
print("expected if the month-end close counts: is_month_end=True, weight=1.0 (20 > avg 14.33)")
print("the same bars with a May bar appended would give Apr is_month_end=True:")
bars2 = bars + [build_bar("X", date(2020,5,1), 20, 20, 20, 20, 1.0, clk)]
rec2 = Rec()
run(rec2, bars2, type("B", (), {"begin_session": lambda s, b: None, "submit": lambda s, o: None,
                              "mark_close": lambda s, b: None, "equity": lambda s: 1.0,
                              "positions": lambda s: {}, "cash": lambda s: 1.0})(), L(), ds[0], bars2[-1].date)
print("Apr 30 session with a May bar after it:", [t for t in rec2.t if t[0] == date(2020,4,30)])
