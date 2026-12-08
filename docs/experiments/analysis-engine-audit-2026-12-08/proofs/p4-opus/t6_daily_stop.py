"""Daily loss stop (3%, ADR-0038) on the $100k account while trading a virtual $2,000: a one-day 50% loss
of the virtual account ($1,000) does not block buys."""
from datetime import date, datetime
from common import FakeData, FakeTrading, RULES, UTC, make_env, run
d = make_env(RULES)
t = FakeTrading(equity=99_000.0, last_equity=100_000.0, positions={"SPY": 10.0})
rc = run(d, datetime(2026, 12, 8, 23, 43, tzinfo=UTC), FakeData(date(2026, 12, 8), price=50.0), t)
print("exit", rc, "today loss $1,000 = 50% of virtual $2,000; sent", [(s[0], s[2], round(s[3], 3), round(s[3]*50, 2)) for s in t.submitted])
