"""Alpaca PAPER broker behind our Broker interface (ROADMAP build order, paper only).

Rules (fail closed):
- Constructing refuses unless paper is exactly True and both env vars
  APCA_API_KEY_ID and APCA_API_SECRET_KEY are non-empty. Keys are read from the
  environment only and are never stored in attributes, logged or put in the ledger.
- The alpaca-py package is imported lazily, only when no client is injected (tests
  inject a fake client and never need alpaca-py or the network).
- Every submit goes through engine.governor.check first; refusals, orders and fills
  are written to the ledger. Only us_equity market orders are supported here.
- A client exception becomes a Rejection naming only the exception type (no message,
  in case it echoes request details).
- Governor state: equity/cash/positions from the account; cumulative_loss =
  max(0, deposited_usd - equity), where deposited_usd is passed by the caller (the
  owner's total deposits, ADR-0005); today_loss = max(0, last_equity - equity);
  orders_today = ledger "order" records from this broker dated today (UTC), so a
  restart does not reset the count if the ledger persists.
- A market order is usually not filled at once, so submit may return Pending; the
  fill is then reconciled later (not built yet).
This module never runs against a live endpoint: paper=True is the only accepted value.
"""
import os
from datetime import datetime, timezone

from engine.broker import Fill, Order, Pending, Rejection
from engine.governor import check

ENV_KEY, ENV_SECRET = "APCA_API_KEY_ID", "APCA_API_SECRET_KEY"


class AdapterError(Exception):
    pass


def _alpaca_request(order):  # pragma: no cover - needs alpaca-py
    from alpaca.trading.enums import OrderSide, TimeInForce
    from alpaca.trading.requests import MarketOrderRequest
    return MarketOrderRequest(symbol=order.symbol, qty=order.qty,
                              side=OrderSide.BUY if order.side == "buy" else OrderSide.SELL,
                              time_in_force=TimeInForce.DAY)


class AlpacaPaperBroker:
    def __init__(self, ledger, limits, deposited_usd, paper=True, client=None,
                 env=None, request_builder=None):
        if paper is not True:
            raise AdapterError("paper must be True: this adapter is paper only")
        env = os.environ if env is None else env
        key, secret = env.get(ENV_KEY), env.get(ENV_SECRET)
        if not key or not secret:
            raise AdapterError(f"{ENV_KEY} and {ENV_SECRET} must be set in the environment")
        if isinstance(deposited_usd, bool) or not isinstance(deposited_usd, (int, float)) or deposited_usd <= 0:
            raise AdapterError("deposited_usd must be a positive number")
        if limits.get("mode") != "paper":
            raise AdapterError("limits mode must be paper")
        if client is None:
            from alpaca.trading.client import TradingClient  # lazy: not needed in tests
            client = TradingClient(key, secret, paper=True)
        self._client = client
        self._ledger, self._limits = ledger, limits
        self._deposited = float(deposited_usd)
        self._build = request_builder or _alpaca_request

    # -- state --------------------------------------------------------------
    def positions(self):
        return {p.symbol: float(p.qty) for p in self._client.get_all_positions()}

    def cash(self):
        return float(self._client.get_account().cash)

    def equity(self):
        return float(self._client.get_account().equity)

    def _orders_today(self):
        today = datetime.now(timezone.utc).date().isoformat()
        return sum(1 for r in self._ledger if r["kind"] == "order"
                   and r["payload"].get("broker") == "alpaca_paper" and r["ts_utc"][:10] == today)

    def _gov_state(self):
        acct = self._client.get_account()
        eq = float(acct.equity)
        return {"equity": eq, "cash": float(acct.cash), "positions": self.positions(),
                "cumulative_loss_usd": max(0.0, self._deposited - eq),
                "today_loss_usd": max(0.0, float(acct.last_equity) - eq),
                "orders_today": self._orders_today()}

    # -- orders -------------------------------------------------------------
    def _refuse(self, source, reasons, order):
        self._ledger.append("refusal", {"source": source, "reasons": list(reasons),
                                        "order": order.to_payload(), "broker": "alpaca_paper"})
        return Rejection(source, tuple(reasons))

    def submit(self, order):
        try:
            if order.asset_class != "us_equity" or order.order_type != "market":
                return self._refuse("broker", ["adapter supports us_equity market orders only"], order)
            decision = check(order.to_governor(), self._gov_state(), self._limits)
        except Exception as e:  # fail closed
            return self._refuse("governor", [f"error before check: {type(e).__name__}"], order)
        if not decision.allowed:
            return self._refuse("governor", decision.reasons, order)
        self._ledger.append("order", {"order": order.to_payload(), "broker": "alpaca_paper"})
        try:
            res = self._client.submit_order(order_data=self._build(order))
        except Exception as e:
            return self._refuse("alpaca", [f"submit failed: {type(e).__name__}"], order)
        oid, status = str(res.id), str(getattr(res.status, "value", res.status))
        filled = float(res.filled_qty or 0)
        if filled > 0 and res.filled_avg_price is not None:
            price = float(res.filled_avg_price)
            self._ledger.append("fill", {"symbol": order.symbol, "side": order.side, "qty": filled,
                                         "price": price, "order_id": oid, "broker": "alpaca_paper"})
            return Fill(order.symbol, order.side, filled, price, 0.0,
                        datetime.now(timezone.utc).date(), 0.0, oid)
        self._ledger.append("note", {"msg": "order submitted, not yet filled", "order_id": oid,
                                     "status": status, "broker": "alpaca_paper"})
        return Pending(oid, status)
