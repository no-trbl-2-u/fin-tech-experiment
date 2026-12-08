import tempfile, os, types
from engine.ledger import Ledger
from engine.alpaca_adapter import AlpacaPaperBroker
from engine.governor import load_limits
ENV = {"APCA_API_KEY_ID": "k", "APCA_API_SECRET_KEY": "s"}
def ns(**k): return types.SimpleNamespace(**k)
class Fake:
    def __init__(self, equity=100000.0, cash=100000.0, last_equity=100000.0):
        self.equity, self.cash, self.last_equity = equity, cash, last_equity
        self.positions, self.orders, self.submits, self.raise_after = [], {}, [], False
        self.n = 0
    def get_account(self): return ns(equity=self.equity, cash=self.cash, last_equity=self.last_equity)
    def get_all_positions(self): return self.positions
    def submit_order(self, order_data):
        self.n += 1
        self.submits.append(order_data)
        o = ns(id=f"id{self.n}", status="new", filled_qty="0", filled_avg_price=None)
        self.orders[order_data["client_order_id"]] = o
        if self.raise_after: raise TimeoutError("boom")
        return o
    def get_order_by_client_id(self, c): return self.orders[c]
    def cancel_order_by_id(self, i): pass
def mk(tmp, client=None, **kw):
    led = Ledger(os.path.join(tmp, "l.jsonl"))
    lim = load_limits("config/limits.yaml")
    stop = os.path.join(tmp, "nostop")  # file must not exist; parent exists
    return led, AlpacaPaperBroker(led, lim, 2000.0, client=client or Fake(), env=ENV, stop_path=stop, **kw)
def builder(order, coid): return {"symbol": order.symbol, "side": order.side, "client_order_id": coid,
                                  "qty": order.qty}
