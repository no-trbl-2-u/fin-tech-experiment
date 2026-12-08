"""(C) symbol change in the rules file while the old symbol is held; (D) $2,000 cap trims gains daily;
(E) ADR-0038 drawdown limits measured on the $100k account, not the $2,000 virtual account."""
import json
from datetime import date, datetime
from common import FakeData, FakeTrading, RULES, UTC, make_env, run

now = datetime(2026, 12, 8, 23, 43, tzinfo=UTC)
bars = FakeData(date(2026, 12, 8), price=100.0)

# C: rules now say QQQ; the account still holds the SPY bought under the old rule
d = make_env(RULES.replace("SPY", "QQQ"))
t = FakeTrading(positions={"SPY": 19.9})
rc = run(d, now, bars, t)
print("C exit", rc, "sent", t.submitted)

# D: buy-and-hold SPY, position bought at $100 for ~$1,990, price now $110 (virtual account worth ~$2,189)
d = make_env(RULES)
t = FakeTrading(positions={"SPY": 19.900497})
rc = run(d, now, FakeData(date(2026, 12, 8), price=110.0), t)
print("D exit", rc, "sent", [(s[0], s[2], round(s[3], 4), round(s[3] * 110, 2)) for s in t.submitted])

# E: the virtual $2,000 position has lost 60% ($1,200). Account 100,000 -> 98,800. Peak note 100,000.
d = make_env(RULES)
t = FakeTrading(equity=98_800.0, last_equity=98_800.0, positions={"SPY": 19.900497})
# seed the peak via one earlier dry run at full equity
t0 = FakeTrading(equity=100_000.0, positions={"SPY": 19.900497})
run(d, datetime(2026, 12, 7, 23, 43, tzinfo=UTC), FakeData(date(2026, 12, 7), price=100.0), t0, submit=False)
rc = run(d, now, FakeData(date(2026, 12, 8), price=40.0), t)
notes = [json.loads(l)["payload"].get("msg") for l in open(f"{d}/ledger.jsonl")]
print("E exit", rc, "derisk notes:", [n for n in notes if n and n.startswith("safety_derisk")],
      "sent", [(s[0], s[2], round(s[3], 4), round(s[3] * 40, 2)) for s in t.submitted])
print("E virtual drawdown 60% vs ADR-0038 de-risk 15% / halt 22%; account drawdown",
      round((100_000 - 98_800) / 100_000 * 100, 2), "%")
