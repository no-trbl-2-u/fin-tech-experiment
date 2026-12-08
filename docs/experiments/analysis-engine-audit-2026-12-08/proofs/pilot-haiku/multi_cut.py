# Synthetic: SPY -> IEF switch with a gap-down SPY open; fake broker fills at open, no costs.
from datetime import date
from engine.data import SessionClock, build_bar
from engine.backtest import run_multi
from engine.strategies import Context

clock = SessionClock(use_calendar=False)
D = [date(2020, 1, 2), date(2020, 1, 3), date(2020, 1, 6), date(2020, 1, 7)]

def bars(sym, opens, closes):
    return tuple(build_bar(sym, d, o, max(o, c), min(o, c), c, 1000.0, clock)
                 for d, o, c in zip(D, opens, closes))

spy = bars("SPY", [100, 100, 95, 95], [100, 100, 95, 95])
ief = bars("IEF", [50, 50, 50, 50], [50, 50, 50, 50])

class Switch:
    def target_weights(self, visible, ctx):
        last = max(b.date for b in visible)
        return {"SPY": 0.0, "IEF": 1.0} if last >= date(2020, 1, 3) else {"SPY": 1.0, "IEF": 0.0}

class Ledger:
    def __init__(self): self.rows = []
    def append(self, kind, payload): self.rows.append((kind, payload))

class FakeBroker:
    def __init__(self, cash):
        self._cash, self.pos, self.marks, self.open, self.fills = cash, {}, {}, {}, []
        self.today = None
    def begin_session(self, bar):
        self.today = bar.date; self.open[bar.symbol] = bar.open; self.marks[bar.symbol] = bar.open
    def submit(self, o):
        px = self.open[o.symbol]
        if o.side == "buy":
            self._cash -= o.qty * px; self.pos[o.symbol] = self.pos.get(o.symbol, 0) + o.qty
        else:
            self._cash += o.qty * px; self.pos[o.symbol] = self.pos.get(o.symbol, 0) - o.qty
        self.fills.append((self.today.isoformat(), o.symbol, o.side, o.qty, px))
    def mark_close(self, bar): self.marks[bar.symbol] = bar.close
    def equity(self): return self._cash + sum(q * self.marks[s] for s, q in self.pos.items() if q)
    def positions(self): return {s: q for s, q in self.pos.items() if q}
    def cash(self): return self._cash

for frac in (True, False):
    b, L = FakeBroker(10000.0), Ledger()
    run_multi(Switch(), {"SPY": spy, "IEF": ief}, b, L, D[0], D[-1], asset_class="us_equity", fractional=frac)
    print(f"fractional={frac} fills:")
    for f in b.fills: print("   ", f)
    print("   notes:", [p["msg"] for k, p in L.rows if k == "note"])
