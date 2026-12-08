"""Can the paper run send a doubled order? (a) manual dispatch after the 23:43 UTC scheduled run, crossing
UTC midnight while the first order is still pending (after hours); (b) a weekday market holiday."""
from datetime import date, datetime
from common import FakeData, FakeTrading, RULES, UTC, make_env, run

# (a) Thu 2026-12-03 23:43 UTC scheduled submit, then manual submit at 00:30 UTC (19:30 EST, same NY evening)
d = make_env(RULES)
t = FakeTrading()
rc1 = run(d, datetime(2026, 12, 3, 23, 43, tzinfo=UTC), FakeData(date(2026, 12, 3)), t)
rc2 = run(d, datetime(2026, 12, 4, 0, 30, tzinfo=UTC), FakeData(date(2026, 12, 3)), t)
print("A exit codes", rc1, rc2, "orders sent:", [(s[0], s[2], s[3]) for s in t.submitted])
print("A total buy notional at $100:", sum(s[3] for s in t.submitted) * 100)

# (b) Wed 2026-11-25 scheduled submit; Thu 2026-11-26 (Thanksgiving, NYSE closed) scheduled submit.
d = make_env(RULES)
t = FakeTrading()
rc1 = run(d, datetime(2026, 11, 25, 23, 43, tzinfo=UTC), FakeData(date(2026, 11, 25)), t)
rc2 = run(d, datetime(2026, 11, 26, 23, 43, tzinfo=UTC), FakeData(date(2026, 11, 25)), t)
print("B exit codes", rc1, rc2, "orders sent:", [(s[0], s[2], s[3]) for s in t.submitted])
print("B total buy notional at $100:", sum(s[3] for s in t.submitted) * 100)
