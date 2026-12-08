"""ADR-0038 latches in the CI workflow: persist-ledger carries only ledger.jsonl to the paper-ledger branch,
so a latch file written beside the ledger is gone at the next run. Mimic that copy and re-run."""
import os
import shutil
from datetime import date, datetime
from common import FakeData, FakeTrading, RULES, UTC, make_env, run

d = make_env(RULES)
# day 1: peak 100,000
run(d, datetime(2026, 12, 7, 23, 43, tzinfo=UTC), FakeData(date(2026, 12, 7)),
    FakeTrading(equity=100_000.0, positions={"SPY": 19.9}), submit=False)
# day 2: account 23% below peak -> halt trips
t2 = FakeTrading(equity=77_000.0, positions={"SPY": 19.9})
rc2 = run(d, datetime(2026, 12, 8, 23, 43, tzinfo=UTC), FakeData(date(2026, 12, 8), price=60.0), t2)
print("day2 exit", rc2, "latch files:", sorted(f for f in os.listdir(d) if "latch" in f), "sent", t2.submitted)

# CI: next run starts from a fresh checkout + ledger.jsonl from the branch only
d2 = make_env(RULES)
shutil.copy(f"{d}/ledger.jsonl", f"{d2}/ledger.jsonl")
t3 = FakeTrading(equity=79_000.0, last_equity=79_000.0, positions={"SPY": 5.0})   # 21% below peak
rc3 = run(d2, datetime(2026, 12, 9, 23, 43, tzinfo=UTC), FakeData(date(2026, 12, 9), price=60.0), t3)
print("day3 (fresh dir, same ledger) exit", rc3, "latch files:", sorted(f for f in os.listdir(d2) if "latch" in f),
      "sent", [(s[0], s[2], round(s[3], 3)) for s in t3.submitted])
# same day 3 on the PC, where the latch file survives
t4 = FakeTrading(equity=79_000.0, last_equity=79_000.0, positions={"SPY": 5.0})
rc4 = run(d, datetime(2026, 12, 9, 23, 43, tzinfo=UTC), FakeData(date(2026, 12, 9), price=60.0), t4)
print("day3 (latch kept) exit", rc4, "sent", [(s[0], s[2], round(s[3], 3)) for s in t4.submitted])
