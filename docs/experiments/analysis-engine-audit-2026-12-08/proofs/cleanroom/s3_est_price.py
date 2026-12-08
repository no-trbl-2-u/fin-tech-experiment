"""S3: est_price handed to the governor. Engine strategies.py:332 uses the last close; frozen sim used the sizing
price close x (1+buffer). With open marks (S1) the cap check (held+qty) x est_price <= equity flips on a gap down."""
from _common import *
d0, d1 = date(2020, 4, 24), date(2020, 4, 27)
for est in (100.0, 100 * 1.00515):
    eb, led = eng_broker()
    eb.begin_session(ebar(d0, 100, 100)); eb.submit(Order("QQQ", "buy", 14.9, est_price=100, signal_date=date(2020, 4, 23)))
    eb.mark_close(ebar(d0, 100, 100))
    eb.begin_session(ebar(d1, 99.8, 99.8))           # -0.2% gap
    q = int((2000 / (100 * 1.00515) - 14.9) * 1e6) / 1e6     # vol target 0.75 -> 1.0
    r = eb.submit(Order("QQQ", "buy", q, est_price=est, signal_date=d0))
    print(f"est_price {est:.3f}:", getattr(r, "reasons", None) or "filled")
