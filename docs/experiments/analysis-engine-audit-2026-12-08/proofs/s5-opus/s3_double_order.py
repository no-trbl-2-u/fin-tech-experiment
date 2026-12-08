"""Two submit runs on the same ET evening, either side of 00:00 UTC. Run 1's DAY market order is queued
(after hours, not filled). Does run 2 send the same buy again?  Expected: no (the exposure is already ordered)."""
import os, shutil, sys
from datetime import date, datetime, timezone
from types import SimpleNamespace as NS
import yaml
sys.path.insert(0, "tests"); sys.path.insert(0, "scripts")
import daily_paper_run as cli
import engine.ledger as ledger_mod
from helpers import relaxed_limits
from synth import weekdays

D = "/tmp/engine-audit-proofs/s5-opus/s3"
shutil.rmtree(D, ignore_errors=True); os.makedirs(D + "/exp")
UTC = timezone.utc
ENV = {"APCA_API_KEY_ID": "dummy", "APCA_API_SECRET_KEY": "dummy"}
open(D + "/limits.yaml", "w").write(yaml.safe_dump(relaxed_limits()))
open(D + "/exp/0001-x.md", "w").write("- status: shakedown\n")


class FakeData:
    def __init__(self):
        ds = [d for d in weekdays(date(2025, 8, 1), 400) if d <= date(2026, 12, 7)][-300:]
        self.bars = [NS(timestamp=datetime(d.year, d.month, d.day, 5, tzinfo=UTC), open=500.0, high=501.0,
                        low=499.0, close=500.0 + i * 0.1, volume=1000) for i, d in enumerate(ds)]
    def get_stock_bars(self, req): return NS(data={"SPY": self.bars})


class FakeTrading:
    def __init__(self):
        self.acct = NS(equity="100000", cash="100000", last_equity="100000")
        self.sent, self.orders = [], {}
    def get_account(self): return self.acct
    def get_all_positions(self): return []            # queued order: nothing held yet
    def submit_order(self, order_data):
        self.sent.append(order_data)
        res = NS(id=f"id-{len(self.sent)}", status=NS(value="accepted"), filled_qty="0", filled_avg_price=None)
        self.orders[order_data[1]] = res
        return res
    def get_order_by_client_id(self, coid): return self.orders[coid]


def go(now, t):
    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None): return now
    ledger_mod.datetime = Frozen
    argv = ["--experiment", "0001", "--limits", D + "/limits.yaml", "--experiments-dir", D + "/exp",
            "--ledger", D + "/p/ledger.jsonl", "--stop-path", D + "/STOP", "--submit"]
    return cli.main(argv, data_client=FakeData(), trading_client=t, request_builder=lambda *a: a,
                    order_builder=lambda o, c: ("REQ", c, o.symbol, o.side, o.qty), env=ENV, now=now)


t = FakeTrading()
print("run1 rc", go(datetime(2026, 12, 7, 23, 43, tzinfo=UTC), t))     # scheduled run, Mon 6:43 pm EST
print("run2 rc", go(datetime(2026, 12, 8, 0, 30, tzinfo=UTC), t))      # manual re-run, Mon 7:30 pm EST
print("orders sent to broker:", [(s[2], s[3], s[4]) for s in t.sent], "(expected 1)")
