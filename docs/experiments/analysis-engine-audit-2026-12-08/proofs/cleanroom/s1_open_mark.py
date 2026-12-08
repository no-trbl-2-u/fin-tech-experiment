"""S1: equity marked at the OPEN when a session begins (broker.py:371), with the day-start equity taken from the
previous close (broker.py:366). The overnight gap counts as today's loss and shrinks the equity the governor sees.
Spec: sim-broker.md:15 'daily loss = fall from the session-start equity' and governor.md rule 6/8 say nothing on
when marks move. Frozen sim: marks stay at the last close until the close is marked."""
from _common import *
d0, d1 = date(2020, 4, 24), date(2020, 4, 27)
def eng(open_px):
    eb, led = eng_broker()
    eb.begin_session(ebar(d0, 100, 100)); eb.submit(Order("QQQ", "buy", 10.0, est_price=100, signal_date=date(2020, 4, 23)))
    eb.mark_close(ebar(d0, 100, 100))
    eb.begin_session(ebar(d1, open_px, open_px))
    return eb.submit(Order("QQQ", "buy", 5.0, est_price=100, signal_date=d0))
def my(open_px):
    mb = my_broker(); mb.begin_session(d0, {"QQQ": 100})
    mb.submit(dict(symbol="QQQ", side="buy", qty=10.0, est_price=100, asset_class="us_equity", order_type="market", signal_date=date(2020, 4, 23)))
    mb.mark({"QQQ": 100}); mb.begin_session(d1, {"QQQ": open_px})
    f = mb.submit(dict(symbol="QQQ", side="buy", qty=5.0, est_price=100, asset_class="us_equity", order_type="market", signal_date=d0))
    return f or mb.refusals[-1][2]
for px in (99.0, 93.0):   # -1% gap: 10 sh x $1 = $10 loss (0.5%); -7% gap: $70 loss = 3.6% of equity > 3% stop
    r = eng(px)
    print(f"open {px}: engine", getattr(r, "reasons", None) or f"fill {r.qty}", "| frozen sim", my(px) if isinstance(my(px), str) else "fill")
