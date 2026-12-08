"""submit_order raises (e.g. read timeout) although Alpaca accepted the order; it later fills.
Does refresh_pending record the fill? Expected: yes (the order has a client_order_id and can be looked up)."""
import os, shutil
from types import SimpleNamespace as NS
from datetime import date
from engine.alpaca_adapter import AlpacaPaperBroker
from engine.broker import Order
from engine.ledger import Ledger
from engine.reconcile import reconcile, record_starting_cash
import sys; sys.path.insert(0, "tests")
from helpers import relaxed_limits

D = "/tmp/engine-audit-proofs/s5-opus/s2"
shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
ENV = {"APCA_API_KEY_ID": "dummy", "APCA_API_SECRET_KEY": "dummy"}


class TimeoutAfterAccept:
    def __init__(self):
        self.acct = NS(equity="2000", cash="2000", last_equity="2000")
        self.orders = {}
        self.pos = []
    def get_account(self): return self.acct
    def get_all_positions(self): return self.pos
    def submit_order(self, order_data):
        coid = order_data[1]
        self.orders[coid] = NS(id="oid-1", status="accepted", filled_qty="0", filled_avg_price=None)
        raise TimeoutError("read timed out")          # the broker has the order
    def get_order_by_client_id(self, coid):
        return self.orders[coid]
    def cancel_order_by_id(self, oid): pass


t = TimeoutAfterAccept()
led = Ledger(os.path.join(D, "l.jsonl"))
record_starting_cash(led, 2000, broker="alpaca_paper")
stop = os.path.join(D, "STOP")
b = AlpacaPaperBroker(led, relaxed_limits(), 2000.0, client=t, env=ENV, stop_path=stop,
                      request_builder=lambda o, c: ("REQ", c))
r = b.submit(Order("SPY", "buy", 2, est_price=500.0, signal_date=date(2026, 12, 7)))
print("submit result:", type(r).__name__, r)
# Next day: the broker filled it
coid = next(iter(t.orders))
t.orders[coid] = NS(id="oid-1", status="filled", filled_qty="2", filled_avg_price="501")
t.pos = [NS(symbol="SPY", qty="2", asset_class="us_equity")]
t.acct = NS(equity="2000", cash=str(2000 - 1002), last_equity="2000")
fu = b.refresh_pending(60)
print("refresh_pending:", fu)
fills = [x for x in led if x["kind"] == "fill"]
print("fill records in ledger:", len(fills), "(expected 1)")
rep = reconcile(led, b.positions(), b.cash(), 0.01, broker="alpaca_paper", record=False)
print("reconcile ok:", rep.ok, rep.differences)
