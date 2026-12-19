"""Spec 37, chunk 37.6 (A6): scripts/crypto_order.py is the only way a crypto paper order is sent. Fake client, data
and clock: no network, no keys, nothing is ever sent to Alpaca. The real adapter runs on the fake client and writes a
real ledger."""
import ast
import io
import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import alpaca_adapter as aa  # noqa: E402
from engine import ledger as ledger_mod  # noqa: E402
from engine.cryptotrade import coins as coinlist  # noqa: E402
from engine.cryptotrade import config as cconfig  # noqa: E402
import crypto_order as cli  # noqa: E402

UTC = timezone.utc
ENV = {"APCA_API_KEY_ID": "dummy-id-for-tests", "APCA_API_SECRET_KEY": "dummy-secret-for-tests"}
NOW = datetime(2026, 12, 11, 14, 0, tzinfo=UTC)
SPEC = coinlist.CoinSpec(Decimal("0.000001"), Decimal("0.000001"), Decimal("0.1"))
FINAL = ("filled", "canceled", "expired", "rejected", "replaced")


class Clock:
    def __init__(self, t):
        self.t = t

    def advance(self, seconds):
        self.t += timedelta(seconds=seconds)


@pytest.fixture
def clock(monkeypatch):
    c = Clock(NOW)

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return c.t if tz else c.t.replace(tzinfo=None)

    monkeypatch.setattr(ledger_mod, "datetime", Frozen)
    return c


class Client:
    """Stands in for TradingClient: keeps orders, fills a market order at once, leaves a stop-limit open."""

    def __init__(self):
        self.orders, self.submitted, self.cancelled = {}, [], []
        self.reject_stop = self.reject_market_sell = self.raise_on_cancel = False
        self.buy_price = "50000"
        self.n = 0

    def submit_order(self, order_data):
        self.submitted.append(dict(order_data))
        self.n += 1
        oid, f = f"o-{self.n}", order_data
        market = f["type"] == "market"
        status, filled = "accepted", "0"
        if market and not (f["side"] == "sell" and self.reject_market_sell):
            status, filled = "filled", f["qty"]
        if (not market and self.reject_stop) or (market and f["side"] == "sell" and self.reject_market_sell):
            status = "rejected"
        o = NS(id=oid, client_order_id=f["client_order_id"], side=NS(value=f["side"]), filled_qty=filled,
               filled_avg_price=self.buy_price if filled != "0" else None, status=NS(value=status),
               symbol=f["symbol"], asset_class=NS(value="crypto"), qty=f["qty"], type=NS(value=f["type"]),
               legs=None, group_id=None, group_role=None, stop_price=f.get("stop_price"),
               limit_price=f.get("limit_price"))
        self.orders[oid] = o
        return o

    def get_orders(self, filter=None):
        return list(self.orders.values())

    def get_order_by_id(self, oid, filter=None):
        return self.orders[oid]

    def get_order_by_client_id(self, coid):
        return next(o for o in self.orders.values() if o.client_order_id == coid)

    def cancel_order_by_id(self, oid):
        self.cancelled.append(oid)
        if self.raise_on_cancel or self.orders[oid].status.value in FINAL:
            raise RuntimeError("cannot cancel")
        self.orders[oid].status = NS(value="canceled")

    def stops(self):
        return [o for o in self.orders.values() if o.type.value == "stop_limit"]


class World:
    def __init__(self, tmp, clock):
        self.tmp, self.clock = tmp, clock
        self.ledger_path = tmp / "cdt-ledger.jsonl"
        self.client = Client()
        self.quote_answer = None
        self.trade_price = Decimal("50000")
        self.coins_answer = {"BTC/USD": SPEC}
        self.built = 0
        self.deps = cli.Deps(now=lambda: self.clock.t, quote=self._quote, trade=self._trade, coins=self._coins,
                             make_broker=self._broker, sleep=lambda s: None, polls=3, poll_wait=0,
                             stop_path=tmp / "NOSTOP")

    def _quote(self, symbol):
        if isinstance(self.quote_answer, Exception):
            raise self.quote_answer
        return self.quote_answer or self.good_quote()

    def good_quote(self, bid="49995", ask="50000", age=2):
        return {"symbol": "BTC/USD", "bid": Decimal(bid), "ask": Decimal(ask), "time": self.clock.t - timedelta(seconds=age)}

    def _trade(self, symbol):
        return {"symbol": symbol, "price": self.trade_price, "time": self.clock.t - timedelta(seconds=3)}

    def _coins(self, cfg):
        if isinstance(self.coins_answer, Exception):
            raise self.coins_answer
        return self.coins_answer

    def _broker(self, ledger, limits, cfg, stop_path):
        self.built += 1
        br = aa.AlpacaPaperBroker(ledger, limits, cfg.pot_usd, paper=True, client=self.client, env=ENV,
                                  stop_path=stop_path, broker_name=cfg.broker)
        br._crypto_builder = lambda f: dict(f)
        br._filter_builder = lambda **k: NS(**k)
        return br

    def decision(self, name="decision.json", **over):
        d = {"symbol": "BTC/USD", "entry": 50000, "stop": 49000.37, "target": 52000,
             "reason": "Reclaimed the hourly high on rising volume; stop under the last higher low.",
             "inputs": [{"kind": "bars", "ref": "BTC/USD 5Min",
                         "time": (self.clock.t - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")}],
             "written_at": (self.clock.t - timedelta(seconds=30)).strftime("%Y-%m-%dT%H:%M:%SZ")}
        d.update(over)
        p = self.tmp / name
        p.write_text(json.dumps(d), encoding="utf-8")
        return p

    def run(self, *args, tick=10, env=None):
        self.clock.advance(tick)
        buf = io.StringIO()
        code = cli.main(["--ledger", str(self.ledger_path), *args], env=dict(ENV if env is None else env),
                        out=buf, deps=self.deps)
        return code, json.loads(buf.getvalue()), buf.getvalue()

    def buy(self, *extra, **over):
        code, out, _ = self.run("buy", "--decision", str(self.decision(**over)), *extra)
        return code, out

    def records(self):
        return list(ledger_mod.Ledger(self.ledger_path)) if self.ledger_path.exists() else []

    def kinds(self):
        return [r["kind"] for r in self.records()]

    def msgs(self):
        return [r["payload"].get("msg") for r in self.records() if r["kind"] == "note"]

    def notes(self, msg):
        return [r["payload"] for r in self.records() if r["kind"] == "note" and r["payload"].get("msg") == msg]

    def config(self, **over):
        c = yaml.safe_load((ROOT / "config" / "crypto_daytrade.yaml").read_text(encoding="utf-8"))
        c.update(over)
        p = self.tmp / "cfg.yaml"
        p.write_text(yaml.safe_dump(c), encoding="utf-8")
        self.deps.config_path = p


@pytest.fixture
def world(tmp_path, clock):
    return World(tmp_path, clock)


def test_happy_buy_decision_first_then_order_fill_and_the_stop_at_the_held_quantity(world):
    code, out = world.buy()
    assert code == 0 and out["outcome"] == "filled" and out["stop_missing"] is False
    assert out["client_order_id"].startswith("cdt-2026-12-11-1-") and len(out["client_order_id"].split("-")[-1]) == 8
    kinds = world.kinds()
    assert kinds[0] == "decision" and kinds.index("decision") < kinds.index("order")
    buy, stop = world.client.submitted
    assert buy["type"] == "market" and buy["side"] == "buy" and buy["qty"] == "0.01" and buy["time_in_force"] == "gtc"
    # held = 0.01 less the 0.25% coin fee, floored to the increment; prices floored to the 0.1 grid (the $500 cap decides: 500 / 50000 = 0.01)
    assert stop["type"] == "stop_limit" and stop["side"] == "sell" and stop["qty"] == "0.009975"
    assert stop["stop_price"] == "49000.3" and stop["limit_price"] == "48510.2"
    placed = world.notes("stop_placed")
    assert len(placed) == 1 and placed[0]["broker"] == "alpaca_paper_cdt" and placed[0]["qty"] == "0.009975"
    assert placed[0]["order_id"] == out["stop"]["order_id"]
    assert all(r["payload"].get("broker") == "alpaca_paper_cdt" for r in world.records() if r["kind"] != "refusal")
    dec_rec = [r for r in world.records() if r["kind"] == "decision"][0]["payload"]
    assert dec_rec["client_order_id"] == out["client_order_id"] and dec_rec["decision"]["symbol"] == "BTC/USD"


def test_a_second_buy_of_a_held_coin_is_refused(world):
    assert world.buy()[0] == 0
    code, out = world.buy()
    assert code == 1 and "already_held" in out["codes"]


def _hold(world, symbol, qty, price="50000"):
    """A remainder or position in the pot: a buy fill written straight to the ledger (the coin fee is taken off)."""
    led = ledger_mod.Ledger(world.ledger_path)
    t = (world.clock.t - timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    coid = f"cdt-2026-12-11-0-{symbol[:3].lower()}"
    led.append("order", {"broker": "alpaca_paper_cdt", "client_order_id": coid, "symbol": symbol, "side": "buy",
                         "qty": qty, "est_price": price})
    led.append("fill", {"broker": "alpaca_paper_cdt", "client_order_id": coid, "symbol": symbol, "side": "buy",
                        "qty": qty, "price": price, "filled_at": t})


def test_status_marks_fee_remainders_dust_and_a_real_position_not(world):
    world.coins_answer = {"BTC/USD": SPEC, "ETH/USD": SPEC, "SOL/USD": SPEC}
    _hold(world, "BTC/USD", "0.00000000013")
    _hold(world, "ETH/USD", "0.0000000003375")
    _hold(world, "SOL/USD", "0.5", "150")
    code, out, _ = world.run("status")
    rows = {p["symbol"]: p for p in out["positions"]}
    assert code == 0 and set(rows) == {"BTC/USD", "ETH/USD", "SOL/USD"}
    assert [rows[k]["dust"] for k in ("BTC/USD", "ETH/USD", "SOL/USD")] == [True, True, False]
    assert all(p["stop"] is None for p in (rows["BTC/USD"], rows["ETH/USD"]))


def test_status_dust_is_false_when_the_coin_spec_cannot_be_read(world):
    _hold(world, "BTC/USD", "0.00000000013")
    world.coins_answer = RuntimeError("down")
    code, out, _ = world.run("status")
    assert code == 0 and [p["dust"] for p in out["positions"]] == [False]
    world.coins_answer = {}                                  # the coin is not on the list
    _, out, _ = world.run("status")
    assert [p["dust"] for p in out["positions"]] == [False]


def test_a_coin_held_only_as_dust_can_be_bought(world):
    _hold(world, "BTC/USD", "0.00000000013")
    code, out = world.buy()
    assert code == 0 and out["outcome"] == "filled" and "already_held" not in out.get("codes", [])


def test_a_coin_held_as_dust_is_still_refused_when_its_spec_cannot_be_read(world):
    _hold(world, "BTC/USD", "0.00000000013")
    world.coins_answer = RuntimeError("down")
    code, out = world.buy()
    assert code == 1 and "already_held" in out["codes"] and world.client.submitted == []


def test_dry_sends_nothing_and_writes_a_note(world):
    code, out = world.buy("--dry")
    assert code == 0 and out["outcome"] == "dry_run" and out["sent"] is False
    assert world.client.submitted == [] and world.built == 0
    assert world.kinds() == ["note"] and world.msgs() == ["dry_run"]


def _no_send(world, code, out, want):
    assert code == 1 and out["outcome"] == "refused" and out["sent"] is False and want in out["codes"], out
    assert world.client.submitted == [] and world.built == 0
    assert "order" not in world.kinds() and "decision" not in world.kinds()
    ref = [r for r in world.records() if r["kind"] == "refusal"]
    assert ref and want in ref[-1]["payload"]["codes"] and out["record_written"] is True


def test_refusal_decision_missing(world):
    code, out, _ = world.run("buy", "--decision", str(world.tmp / "nope.json"))
    _no_send(world, code, out, "decision_missing")


def test_refusal_decision_invalid_and_bad_levels(world):
    code, out = world.buy(extra="x")
    _no_send(world, code, out, "decision_invalid")
    code, out = world.buy(stop=50500)
    _no_send(world, code, out, "bad_levels")
    code, out = world.buy(symbol="BTCUSD")
    _no_send(world, code, out, "decision_invalid")


@pytest.mark.parametrize("hh,mm", [(12, 59), (20, 30), (22, 0)])
def test_refusal_outside_the_entry_window(world, hh, mm):
    world.clock.t = datetime(2026, 12, 11, hh, mm, tzinfo=UTC) - timedelta(seconds=10)
    code, out = world.buy()
    _no_send(world, code, out, "outside_entry_window")


def test_entry_window_edges_are_open(world):
    world.clock.t = datetime(2026, 12, 11, 20, 29, 40, tzinfo=UTC)
    assert world.buy("--dry")[0] == 0


def test_refusal_halt_latch(world):
    world.clock.t = NOW - timedelta(hours=1)
    ledger_mod.Ledger(world.ledger_path).append("note", {"msg": "safety_latch_set", "latch": "halt",
                                                         "broker": "alpaca_paper_cdt"})
    world.clock.t = NOW
    code, out = world.buy()
    assert code == 1 and "latch" in out["codes"] and world.client.submitted == []


def test_refusal_trades_cap(world):
    world.config(max_trades_per_day=1)
    assert world.buy()[0] == 0
    world.client.orders.clear()
    ledger_mod.Ledger(world.ledger_path).append("refusal", {"broker": "alpaca_paper_cdt", "client_order_id": "x"})
    code, out = world.buy(symbol="BTC/USD")
    assert code == 1 and "max_trades" in out["codes"]


def test_refusal_coin_not_tradable_or_coin_list_unreadable(world):
    world.coins_answer = {}
    code, out = world.buy()
    _no_send(world, code, out, "not_tradable")
    world.coins_answer = RuntimeError("boom")
    code, out = world.buy()
    _no_send(world, code, out, "not_tradable")


def test_refusal_quote_stale_crossed_unavailable_and_far_ask(world):
    world.quote_answer = world.good_quote(age=61)
    _no_send(world, *world.buy(), "quote_stale")
    world.quote_answer = world.good_quote(bid="50010", ask="50000")
    _no_send(world, *world.buy(), "quote_crossed")
    world.quote_answer = RuntimeError("down")
    _no_send(world, *world.buy(), "quote_unavailable")
    # entry 50000, stop 49000.37: the risk is 999.63; 10% of it is 99.963
    world.quote_answer = world.good_quote(bid="50100", ask="50100")
    _no_send(world, *world.buy(), "price_moved")
    world.quote_answer = world.good_quote(bid="50090", ask="50099")
    assert world.buy("--dry")[0] == 0


def test_refusal_sizing_gives_zero(world):
    world.coins_answer = {"BTC/USD": coinlist.CoinSpec(Decimal("0.02"), Decimal("0.000001"), Decimal("0.1"))}
    code, out = world.buy()
    _no_send(world, code, out, "below_min_order_size")


def test_refusal_governor(world, tmp_path):
    lim = yaml.safe_load((ROOT / "config" / "limits.yaml").read_text(encoding="utf-8"))
    lim["blocked_symbols"] = ["BTC"]
    p = tmp_path / "limits.yaml"
    p.write_text(yaml.safe_dump(lim), encoding="utf-8")
    world.deps.limits_path = p
    code, out = world.buy()
    _no_send(world, code, out, "governor")


def test_refusal_ledger_unreadable(world):
    world.ledger_path.write_text("not json\n", encoding="utf-8")
    code, out = world.buy()
    assert code == 1 and out["outcome"] == "refused" and "ledger_unreadable" in out["codes"]
    assert world.client.submitted == []


def test_refusal_config_unreadable(world):
    world.deps.config_path = world.tmp / "missing.yaml"
    code, out = world.buy()
    assert code == 1 and "config_unreadable" in out["codes"] and world.client.submitted == []


def test_refusal_stop_flag_from_the_adapter(world):
    (world.tmp / "NOSTOP").write_text("x")
    code, out = world.buy()
    assert code == 1 and "adapter_refused" in out["codes"] and world.client.submitted == []
    assert world.kinds().count("decision") == 1      # the decision is on record even though the adapter refused


def test_stop_cannot_be_placed_is_loud_and_exit_1(world):
    world.client.reject_stop = True
    code, out = world.buy()
    assert code == 1 and out["outcome"] == "filled" and out["stop_missing"] is True and "STOP MISSING" in out["loud"]
    assert out["stop"]["placed"] is False and world.notes("stop_placed") == []


def test_stop_send_raising_is_flagged_missing_and_not_resent(world):
    real = world.client.submit_order

    def boom(order_data):
        if order_data["type"] == "stop_limit":
            raise TimeoutError("net")
        return real(order_data)
    world.client.submit_order = boom
    code, out = world.buy()
    assert code == 1 and out["stop_missing"] is True and out["stop"].get("unknown") is True


def test_buy_that_is_not_filled_yet_is_pending_and_refresh_places_the_stop(world):
    real = world.client.submit_order
    state = {"first": True}

    def slow(order_data):
        o = real(order_data)
        if state["first"]:
            state["first"] = False
            o.status, o.filled_qty, o.filled_avg_price = NS(value="accepted"), "0", None
        return o
    world.client.submit_order = slow
    code, out = world.buy()
    assert code == 0 and out["outcome"] == "pending" and len(world.client.submitted) == 1
    o = world.client.orders["o-1"]
    o.status, o.filled_qty, o.filled_avg_price = NS(value="filled"), "0.01", "50000"
    code, out, _ = world.run("refresh")
    assert code == 0 and out["fills"] and out["stops"][0]["action"] == "placed"
    assert world.client.submitted[-1]["qty"] == "0.009975" and len(world.notes("stop_placed")) == 1


def test_sell_target_cancels_the_stop_confirms_then_sells(world):
    assert world.buy()[0] == 0
    world.trade_price = Decimal("52000")
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD")
    assert code == 0 and out["outcome"] == "sold", out
    assert world.client.cancelled == ["o-2"] and world.client.orders["o-2"].status.value == "canceled"
    sell = world.client.submitted[-1]
    assert sell["side"] == "sell" and sell["type"] == "market" and sell["qty"] == "0.009975"
    seq = world.msgs()
    assert seq.index("stop_cancelled") < seq.index("target_sell")
    fills = [r["payload"] for r in world.records() if r["kind"] == "fill"]
    assert fills[-1]["side"] == "sell" and fills[-1]["client_order_id"] == out["client_order_id"]
    order_recs = [r for r in world.records() if r["kind"] == "order"]
    assert order_recs[-1]["payload"]["order"]["side"] == "sell"


def test_sell_target_below_the_target_does_nothing(world):
    assert world.buy()[0] == 0
    n, n_rec = len(world.client.submitted), len(world.records())
    world.trade_price = Decimal("51999")
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD")
    assert code == 0 and out["outcome"] == "below_target"
    assert len(world.client.submitted) == n and world.client.cancelled == [] and len(world.records()) == n_rec


def test_sell_target_when_the_stop_already_filled(world):
    assert world.buy()[0] == 0
    stop = world.client.orders["o-2"]
    stop.status, stop.filled_qty, stop.filled_avg_price = NS(value="filled"), "0.009975", "49000"
    world.trade_price = Decimal("52000")
    n = len(world.client.submitted)
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD")
    assert code == 0 and out["outcome"] == "stop_filled" and len(world.client.submitted) == n
    sells = [r["payload"] for r in world.records() if r["kind"] == "fill" and r["payload"]["side"] == "sell"]
    assert len(sells) == 1 and sells[0]["price"] == 49000.0
    assert all(Decimal(q["qty"]) < Decimal("0.000001") for q in out["pot"]["positions"])


def test_sell_target_does_not_sell_when_the_cancel_is_not_confirmed(world):
    assert world.buy()[0] == 0
    world.client.raise_on_cancel = True            # the stop stays "accepted"
    world.trade_price = Decimal("52000")
    n = len(world.client.submitted)
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD")
    assert code == 1 and "stop_not_canceled" in out["codes"] and len(world.client.submitted) == n


def test_sell_target_now_needs_a_reason_and_sells_below_target(world):
    assert world.buy()[0] == 0
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD", "--now")
    assert code == 1 and "reason_missing" in out["codes"]
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD", "--now", "--reason", "momentum faded")
    assert code == 0 and out["outcome"] == "sold" and out["early"] is True
    assert world.notes("target_sell")[0]["reason"] == "momentum faded"


def test_sell_target_of_a_coin_not_held_is_refused(world):
    code, out, _ = world.run("sell-target", "--symbol", "ETH/USD", "--now", "--reason", "x")
    assert code == 1 and "not_held" in out["codes"]


def test_sell_target_market_sell_refused_puts_the_stop_back(world):
    assert world.buy()[0] == 0
    world.client.reject_market_sell = True
    world.trade_price = Decimal("52000")
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD")
    assert code == 1 and out["outcome"] == "refused" and out["stop"]["placed"] is True
    assert out["stop_missing"] is False and len(world.client.stops()) == 2
    assert world.client.submitted[-1]["type"] == "stop_limit"


def test_refresh_replaces_a_missing_stop_and_leaves_a_live_one(world):
    assert world.buy()[0] == 0
    n = len(world.client.submitted)
    code, out, _ = world.run("refresh")
    assert code == 0 and out["stops"][0]["action"] == "live" and len(world.client.submitted) == n
    world.client.orders["o-2"].status = NS(value="canceled")      # Alpaca no longer has the stop
    code, out, _ = world.run("refresh")
    assert code == 0 and out["stops"][0]["action"] == "placed" and out["stop_missing"] is False
    new = world.client.submitted[-1]
    assert new["type"] == "stop_limit" and new["qty"] == "0.009975" and new["stop_price"] == "49000.3"
    assert len(world.notes("stop_placed")) == 2


def test_refresh_reports_a_stop_that_cannot_be_replaced(world):
    assert world.buy()[0] == 0
    world.client.orders["o-2"].status = NS(value="canceled")
    world.client.reject_stop = True
    code, out, _ = world.run("refresh")
    assert code == 1 and out["stop_missing"] is True and "STOP MISSING" in out["loud"]


def test_refresh_writes_a_stop_fill(world):
    assert world.buy()[0] == 0
    stop = world.client.orders["o-2"]
    stop.status, stop.filled_qty, stop.filled_avg_price = NS(value="filled"), "0.009975", "49000"
    code, out, _ = world.run("refresh")
    assert code == 0 and any(f["side"] == "sell" for f in out["fills"]) and all(Decimal(q["qty"]) < Decimal("0.000001") for q in out["pot"]["positions"])


def test_status_reports_the_pot_and_writes_nothing(world):
    code, out, _ = world.run("status")
    assert code == 0 and Decimal(out["cash"]) == 2000 and out["in_session"] is True and out["entry_allowed"] is True
    assert out["now_utc"].endswith("Z") and out["risk_usd"] == "10.0" and out["max_position_usd"] == "500.0"
    assert set(out["latches"]) == {"daily_loss_stop", "derisk", "halt"} and out["positions"] == []
    assert not world.ledger_path.exists()
    assert world.buy()[0] == 0
    n = len(world.records())
    code, out, _ = world.run("status")
    pos = out["positions"][0]
    assert pos["symbol"] == "BTC/USD" and Decimal(pos["qty"]) == Decimal("0.01") * Decimal("0.9975") and pos["mark"] == "50000"
    assert len(world.records()) == n
    world.clock.t = datetime(2026, 12, 11, 22, 0, tzinfo=UTC)
    _, out, _ = world.run("status")
    assert out["in_session"] is False and out["entry_allowed"] is False


def test_usage_errors_exit_2(world):
    assert world.run("buy")[0] == 2
    assert world.run("sell-target")[0] == 2
    assert world.run("nothing")[0] == 2


def test_output_never_carries_the_keys(world):
    code, out, raw = world.run("status")
    world.buy()
    for cmd in (("refresh",), ("status",)):
        _, _, raw = world.run(*cmd)
        assert all(v not in raw for v in ENV.values())
    assert all(v not in world.ledger_path.read_text(encoding="utf-8") for v in ENV.values())


def test_a_broker_that_cannot_be_built_is_a_refusal(world):
    def bad(*a):
        raise aa.AdapterError("no keys")
    world.deps.make_broker = bad
    code, out = world.buy()
    assert code == 1 and "broker_unavailable" in out["codes"] and "decision" not in world.kinds()


# ---- the cannot-do-wrong static tests --------------------------------------------------------------------------------------

def _tree():
    return ast.parse((ROOT / "scripts" / "crypto_order.py").read_text(encoding="utf-8"))


def test_nothing_imports_the_stock_track():
    for p in (ROOT / "scripts" / "crypto_order.py", ROOT / "engine" / "cryptotrade" / "data.py"):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.ImportFrom):
                assert not (n.module or "").startswith("engine.daytrade") and not (
                    n.module == "engine" and any(a.name == "daytrade" for a in n.names)), p
            if isinstance(n, ast.Import):
                assert not any(a.name.startswith("engine.daytrade") for a in n.names), p


def test_script_is_paper_only_and_never_calls_cancel_stale_or_the_stock_methods():
    src = (ROOT / "scripts" / "crypto_order.py").read_text(encoding="utf-8")
    assert "paper=True" in src and "paper=False" not in src and "paper=paper" not in src
    for word in ("BASE_URL", "base_url", "api.alpaca.markets"):
        assert word not in src
    names = {n.attr for n in ast.walk(_tree()) if isinstance(n, ast.Attribute)} | \
            {n.id for n in ast.walk(_tree()) if isinstance(n, ast.Name)}
    assert not names & {"cancel_stale", "submit_bracket", "sell_by_prefix", "cancel_by_id", "submit_order",
                        "close_position", "close_all_positions", "cancel_orders"}


def test_ledger_kinds_are_the_closed_set_so_crypto_records_are_notes(world):
    assert world.buy()[0] == 0
    assert set(world.kinds()) <= set(ledger_mod.KINDS) and "stop_placed" not in world.kinds()


# ---- engine/cryptotrade/data.py -------------------------------------------------------------------------------------------

@pytest.fixture
def forget_alpaca():
    """data._feed() imports alpaca-py's CryptoFeed; other tests assert alpaca-py is not imported, so drop what was."""
    before = set(sys.modules)
    yield
    for m in set(sys.modules) - before:     # alpaca-py only: numpy and other C extensions cannot be re-imported
        if m == "alpaca" or m.startswith("alpaca."):
            del sys.modules[m]


def test_data_reads_quote_trade_and_bars_through_an_injected_client(monkeypatch, forget_alpaca):
    from engine.cryptotrade import data
    monkeypatch.setattr(data, "request_factory", lambda kind, symbol, **kw: (kind, symbol, kw))
    t = datetime(2026, 12, 11, 14, 0, tzinfo=UTC)

    class C:
        def get_crypto_latest_quote(self, req, feed=None):
            assert feed == "us"
            assert getattr(feed, "value", None) == "us"     # alpaca-py's client reads feed.value
            return {"BTC/USD": NS(bid_price=49995.5, ask_price=50000, bid_size=1, ask_size=2, timestamp=t)}

        def get_crypto_latest_trade(self, req, feed=None):
            assert getattr(feed, "value", None) == "us"
            return {"BTC/USD": NS(price=50001, size=0.5, timestamp=t)}

        def get_crypto_bars(self, req, feed=None):
            assert getattr(feed, "value", None) == "us"
            b = NS(timestamp=t, open=1, high=2, low=0.5, close=1.5, volume=10)
            return NS(data={"BTC/USD": [b]})
    q = data.latest_quote("BTC/USD", client=C())
    assert q["bid"] == Decimal("49995.5") and q["ask"] == Decimal("50000") and q["time"] == t
    assert data.latest_trade("BTC/USD", client=C())["price"] == Decimal("50001")
    bars = data.bars("BTC/USD", t - timedelta(hours=1), t, "5Min", client=C())
    assert bars[0]["close"] == Decimal("1.5")
    with pytest.raises(data.DataError):
        data.bars("BTC/USD", t, t, "7Weeks", client=C())
    with pytest.raises(data.DataError):
        data.latest_quote("ETH/USD", client=C())


def test_data_passes_the_feed_as_alpaca_cryptofeed_not_a_plain_string(monkeypatch, forget_alpaca):
    # alpaca-py builds the path with feed.value: a plain "us" raised AttributeError (dry crypto session 2026-12-11).
    CryptoFeed = pytest.importorskip("alpaca.data.enums").CryptoFeed
    from engine.cryptotrade import data
    monkeypatch.setattr(data, "request_factory", lambda kind, symbol, **kw: (kind, symbol, kw))
    t = datetime(2026, 12, 11, 14, 0, tzinfo=UTC)
    seen = []

    class C:
        def get_crypto_latest_quote(self, req, feed=None):
            seen.append(feed)
            return {"BTC/USD": NS(bid_price=1, ask_price=2, bid_size=1, ask_size=1, timestamp=t)}

        def get_crypto_latest_trade(self, req, feed=None):
            seen.append(feed)
            return {"BTC/USD": NS(price=1, size=1, timestamp=t)}

        def get_crypto_bars(self, req, feed=None):
            seen.append(feed)
            return NS(data={"BTC/USD": [NS(timestamp=t, open=1, high=1, low=1, close=1, volume=1)]})
    data.latest_quote("BTC/USD", client=C())
    data.latest_trade("BTC/USD", client=C())
    data.bars("BTC/USD", t - timedelta(hours=1), t, "5Min", client=C())
    assert len(seen) == 3
    assert all(isinstance(f, CryptoFeed) and f.value == "us" for f in seen)


# ---- chunk 37.22: a sell is capped at what the account holds ---------------------------------------------------------

def _account_positions(world, available, symbol="BTCUSD", asset="crypto", qty=None):
    p = NS(symbol=symbol, asset_class=NS(value=asset), qty=qty or available, qty_available=available)
    world.client.get_all_positions = lambda: [p]


def _stub(account, pot="0.020643662335", fills="0.020643662"):
    state = NS(positions_by_symbol=lambda: {"BTC/USD": NS(qty=Decimal(pot))})
    cfg = NS(client_order_id_prefix="cdt-", fee_taker_bps=25, quantity_decimals=9)

    class B:
        def crypto_positions_by_prefix(self, *a, **k):
            return {"BTC/USD": {"net_qty": Decimal(fills)}}
    b = B()
    if account is not None:
        def avail():
            if isinstance(account, Exception):
                raise account
            return account
        b.crypto_qty_available = avail
    spec = coinlist.CoinSpec(Decimal("0.000000001"), Decimal("0.000000001"), Decimal("0.1"))
    return b, cfg, state, spec


def _held(account, **kw):
    b, cfg, state, spec = _stub(account, **kw)
    return cli._held_qty(b, cfg, state, "BTC/USD", spec, NOW)


def test_held_qty_the_1e9_case_is_capped_at_the_account_figure():
    qty, pot_q, cap = _held({"BTC/USD": Decimal("0.020643661")})
    assert qty == Decimal("0.020643661") and pot_q == Decimal("0.020643662335")
    assert cap == {"account": "0.020643661", "computed": "0.020643662"}


def test_held_qty_account_equal_or_above_changes_nothing():
    for acct in ("0.020643662", "0.5"):
        qty, _p, cap = _held({"BTC/USD": Decimal(acct)})
        assert qty == Decimal("0.020643662") and cap is None


def test_held_qty_unreadable_position_list_or_broker_without_the_method_is_as_today():
    for acct in (RuntimeError("boom"), None):
        qty, _p, cap = _held(acct)
        assert qty == Decimal("0.020643662") and cap is None


def test_held_qty_a_coin_missing_from_a_read_list_is_not_capped():
    qty, _p, cap = _held({"ETH/USD": Decimal("1")})
    assert qty == Decimal("0.020643662") and cap is None


def test_held_qty_a_coin_listed_with_nothing_available_is_zero_and_reported():
    qty, _p, cap = _held({"BTC/USD": Decimal("0")})
    assert qty == 0 and cap == {"account": "0", "computed": "0.020643662"}


def test_held_qty_the_account_figure_is_floored_to_the_increment():
    qty, _p, cap = _held({"BTC/USD": Decimal("0.0206436619999")})
    assert qty == Decimal("0.020643661") and cap["computed"] == "0.020643662"


def _pending_buy(world):
    real = world.client.submit_order
    state = {"first": True}

    def slow(order_data):
        o = real(order_data)
        if state["first"]:
            state["first"] = False
            o.status, o.filled_qty, o.filled_avg_price = NS(value="accepted"), "0", None
        return o
    world.client.submit_order = slow
    assert world.buy()[1]["outcome"] == "pending"
    o = world.client.orders["o-1"]
    o.status, o.filled_qty, o.filled_avg_price = NS(value="filled"), "0.01", "50000"


def test_stop_placement_sends_the_account_figure_and_reports_the_cap(world):
    _pending_buy(world)
    _account_positions(world, "0.009974")
    code, out, _ = world.run("refresh")
    assert code == 0 and world.client.submitted[-1]["qty"] == "0.009974"
    stop = out["stops"][0]
    assert stop["action"] == "placed"
    assert stop["qty_capped_by_account"] == {"account": "0.009974", "computed": "0.009975"}
    assert world.notes("stop_placed")[0]["qty"] == "0.009974"


def test_stop_placement_unchanged_when_the_account_holds_enough_or_cannot_be_read(world):
    _pending_buy(world)
    _account_positions(world, "0.5")
    code, out, _ = world.run("refresh")
    assert world.client.submitted[-1]["qty"] == "0.009975" and "qty_capped_by_account" not in json.dumps(out)


def test_stop_placement_position_list_raising_is_as_today(world):
    _pending_buy(world)

    def boom():
        raise RuntimeError("secret-bearing text")
    world.client.get_all_positions = boom
    code, out, text = world.run("refresh")
    assert world.client.submitted[-1]["qty"] == "0.009975" and "qty_capped_by_account" not in text


def test_sell_target_sends_the_account_figure_and_reports_the_cap(world):
    assert world.buy()[0] == 0
    _account_positions(world, "0.009974")
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD", "--now", "--reason", "x")
    assert code == 0 and out["outcome"] == "sold"
    assert world.client.submitted[-1]["qty"] == "0.009974"
    assert out["qty_capped_by_account"] == {"account": "0.009974", "computed": "0.009975"}
    assert world.notes("target_sell")[0]["qty"] == "0.009974"


def test_sell_target_unchanged_without_a_lower_account_figure(world):
    assert world.buy()[0] == 0
    _account_positions(world, "0.009975")
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD", "--now", "--reason", "x")
    assert world.client.submitted[-1]["qty"] == "0.009975" and "qty_capped_by_account" not in out


def test_sell_target_coin_missing_from_a_read_list_sells_as_today(world):
    assert world.buy()[0] == 0
    _account_positions(world, "10", symbol="AAPL", asset="us_equity")      # a stock of another track only
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD", "--now", "--reason", "x")
    assert code == 0 and world.client.submitted[-1]["qty"] == "0.009975" and "qty_capped_by_account" not in out


def test_sell_target_coin_listed_with_nothing_available_sends_nothing(world):
    assert world.buy()[0] == 0
    _account_positions(world, "0")
    n = len(world.client.submitted)
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD", "--now", "--reason", "x")
    assert code == 1 and "zero_qty" in out["codes"] and len(world.client.submitted) == n
    assert out["qty_capped_by_account"] == {"account": "0", "computed": "0.009975"}


def test_a_stock_position_in_the_account_never_changes_a_crypto_quantity(world):
    assert world.buy()[0] == 0
    world.client.get_all_positions = lambda: [
        NS(symbol="BTC", asset_class=NS(value="us_equity"), qty="1", qty_available="0.000001"),
        NS(symbol="BTCUSD", asset_class=NS(value="crypto"), qty="0.5", qty_available="0.5")]
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD", "--now", "--reason", "x")
    assert code == 0 and world.client.submitted[-1]["qty"] == "0.009975" and "qty_capped_by_account" not in out


# ---- chunk 37.21: stop resending while the broker keeps refusing --------------------------------------------------------

class Err403(Exception):
    def __init__(self, status=403, code=40310000):
        super().__init__("x")
        self.status_code, self.code, self.message = status, code, "request is forbidden"
        self.response = NS(status_code=status, headers={})


def _refusing_client(world, exc=None, only_sells=True):
    """Every send after this call raises exc (default a 403, code 40310000); world.client.attempts counts them."""
    real = world.client.submit_order
    world.client.attempts, world.client.exc = 0, exc or Err403()

    def send(order_data):
        if order_data["side"] == "sell" or not only_sells:
            world.client.attempts += 1
            if world.client.exc is not None:
                raise world.client.exc
        return real(order_data)
    world.client.submit_order = send


def _held_without_stop(world):
    assert world.buy()[0] == 0
    world.client.orders["o-2"].status = NS(value="canceled")       # Alpaca no longer has the stop
    _refusing_client(world)


def test_refresh_stops_resending_the_stop_after_three_identical_403_and_probes_every_30_minutes(world):
    _held_without_stop(world)
    for n in (1, 2, 3):
        code, out, _ = world.run("refresh", tick=300)
        assert code == 1 and out["stop_missing"] is True and world.client.attempts == n
    assert out["broker_refusing"]["count"] == 3 and out["broker_refusing"]["http_status"] == 403
    assert out["broker_refusing"]["broker_code"] == 40310000 and "stop" in out["broker_refusing"]["next_try"]["BTC/USD"]
    assert "broker_refusing" in out["pot"]["block_reasons"] and out["pot"]["entries_blocked"] is True
    n_orders = world.kinds().count("order")
    code, out, _ = world.run("refresh", tick=300)               # 5 minutes after the third send
    assert code == 1 and world.client.attempts == 3 and world.kinds().count("order") == n_orders
    assert out["stop_missing"] is True and "STOP MISSING" in out["loud"]
    s = out["stops"][0]
    assert s["action"] == "missing" and s["placed"] is False and s["broker_refusing"] is True and s["next_try"]
    code, out, _ = world.run("refresh", tick=1499)              # 29 min 59 s after the third send: still inside
    assert world.client.attempts == 3
    world.run("refresh", tick=1)                                 # 30 min after the third send: the probe goes
    assert world.client.attempts == 4


def test_refresh_a_probe_that_is_accepted_ends_the_state(world):
    _held_without_stop(world)
    for _ in range(3):
        world.run("refresh", tick=300)
    world.client.exc = None                                      # Alpaca takes orders again
    code, out, _ = world.run("refresh", tick=1800)
    assert code == 0 and out["stops"][0]["action"] == "placed" and "broker_refusing" not in out
    assert "broker_refusing" not in out["pot"]["block_reasons"]


def test_a_different_code_a_5xx_and_no_answer_never_start_the_state(world):
    for exc in (Err403(403, 40110000), Err403(500, None), TimeoutError("slow")):
        w = World(world.tmp / f"w{id(exc)}", world.clock)
        w.tmp.mkdir()
        _held_without_stop(w)
        w.client.exc = Err403(403, 40310000)
        w.run("refresh", tick=300)
        w.client.exc = exc
        w.run("refresh", tick=300)
        w.run("refresh", tick=300)
        w.run("refresh", tick=300)
        assert w.client.attempts == 4, exc          # every refresh sent: no run of three identical answers


def test_status_reports_the_block(world):
    _held_without_stop(world)
    code, out, _ = world.run("status")
    assert "broker_refusing" not in out
    for _ in range(3):
        world.run("refresh", tick=300)
    code, out, _ = world.run("status", tick=60)
    b = out["broker_refusing"]
    assert b["http_status"] == 403 and b["broker_code"] == 40310000 and b["count"] == 3 and b["since"] and b["next_try"]
    assert "broker_refusing" in out["block_reasons"] and out["entries_blocked"] is True


def test_buy_is_refused_while_a_coin_is_held_and_nothing_is_sent(world):
    _held_without_stop(world)
    for _ in range(3):
        world.run("refresh", tick=300)
    before = (len(world.client.submitted), len(world.records()))
    world.coins_answer = {"BTC/USD": SPEC, "ETH/USD": SPEC}
    code, out = world.buy(symbol="ETH/USD")
    assert code == 1 and "broker_refusing" in out["codes"] and out["sent"] is False
    assert len(world.client.submitted) == before[0] and world.kinds().count("decision") == 1
    assert world.client.attempts == 3


def test_sell_target_sends_one_probe_per_30_minutes_and_keeps_the_stop_when_it_refuses(world):
    assert world.buy()[0] == 0
    _refusing_client(world)
    for n in (1, 2, 3):
        code, out, _ = world.run("sell-target", "--symbol", "BTC/USD", "--now", "--reason", "t", tick=300)
        assert code == 1 and out["outcome"] == "unknown" and world.client.attempts == n
    n_orders = world.kinds().count("order")
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD", "--now", "--reason", "t", tick=300)
    assert code == 1 and out["sent"] is False and "broker_refusing" in out["codes"] and out["broker_refusing"]
    assert world.client.attempts == 3 and world.kinds().count("order") == n_orders
    assert out["next_try"] and world.client.cancelled == world.client.cancelled[:3]
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD", "--now", "--reason", "t", tick=1500)
    assert world.client.attempts == 4


def test_a_coin_with_no_refused_send_still_gets_its_one_probe(world):
    world.coins_answer = {"BTC/USD": SPEC, "ETH/USD": SPEC}
    _held_without_stop(world)
    for _ in range(3):
        world.run("refresh", tick=300)
    code, out, _ = world.run("refresh", tick=300)
    assert world.client.attempts == 3
    from engine.cryptotrade import refusing
    st = refusing.state(list(world.records()), "alpaca_paper_cdt", world.clock.t)
    assert refusing.may_send(st, "ETH/USD", "stop", world.clock.t) is True
    assert refusing.may_send(st, "BTC/USD", "stop", world.clock.t) is False


def _replay_1213(world):
    """2026-12-13: the buy fills, then the stop-limit sell is refused three times (the buy's own stop send and two
    refresh runs)."""
    _refusing_client(world)
    code, out = world.buy()
    assert code == 1 and out["outcome"] == "filled" and out["stop_missing"] is True
    for _ in range(2):
        world.run("refresh", tick=5)
    assert world.client.attempts == 3


def test_refused_stops_do_not_block_the_market_sell_of_that_coin(world):
    _replay_1213(world)
    code, out, _ = world.run("status", tick=5)
    assert list(out["broker_refusing"]["next_try"]["BTC/USD"]) == ["stop"]
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD", "--now", "--reason", "t", tick=23)
    assert code == 1 and out["outcome"] == "unknown" and world.client.attempts == 4
    assert world.client.submitted == [world.client.submitted[0]]           # only the buy got through; the sell raised
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD", "--now", "--reason", "t", tick=600)
    assert code == 1 and out["sent"] is False and "broker_refusing" in out["codes"] and world.client.attempts == 4
    assert out["next_try"]
    code, out, _ = world.run("refresh", tick=60)                           # the stop's own 30 minutes are not up
    assert world.client.attempts == 4 and out["stops"][0]["broker_refusing"] is True
    code, out, _ = world.run("sell-target", "--symbol", "BTC/USD", "--now", "--reason", "t", tick=1200)
    assert world.client.attempts == 5                                      # its own probe, 30 min after the sell


def test_refresh_loud_line_changes_only_while_the_broker_is_refusing(world):
    _held_without_stop(world)
    world.client.exc = None
    world.client.orders["o-2"].status = NS(value="canceled")
    world.client.reject_stop = True
    code, out, _ = world.run("refresh", tick=300)
    assert out["loud"] == "STOP MISSING: a held coin has no resting stop. Sell it with sell-target --now."
    world.client.reject_stop = False
    world.client.exc = Err403()
    for _ in range(3):
        world.run("refresh", tick=300)
    code, out, _ = world.run("refresh", tick=300)
    assert out["loud"] == ("STOP MISSING: a held coin has no resting stop and the broker is refusing sends (see "
                           "broker_refusing). Run sell-target --now once; if it is refused too, wait for next_try.")


# ---- chunk 37.23: while the broker refuses, the probe is a labelled far-off limit buy, never a market buy ---------------

def _nothing_held_three_refused(world):
    """Three refused buys (sends that raised 403) and nothing held: the state holds."""
    _refusing_client(world, only_sells=False)
    for _ in range(3):
        world.clock.advance(60)
        code, out = world.buy()
        assert out.get("outcome_unknown") is True
    assert world.client.attempts == 3
    code, out, _ = world.run("status", tick=1)
    assert out["broker_refusing"]["count"] == 3
    world.last_refused = world.clock.t


def _probes(world):
    return [o for o in world.client.submitted if o["client_order_id"].startswith("cdt-probe-")]


def _order_records(world, probe=True):
    return [r["payload"] for r in world.records() if r["kind"] == "order" and (r["payload"].get("probe") is True) == probe]


def test_buy_is_refused_whatever_the_time_and_sends_nothing_while_nothing_is_held(world):
    _nothing_held_three_refused(world)
    before = (world.client.attempts, len(world.records()) - 0)
    for tick in (10, 1700, 1800, 7200):                          # inside, at and long after the 30 minutes
        code, out = world.buy()
        world.clock.advance(tick)
        assert code == 1 and "broker_refusing" in out["codes"] and out["sent"] is False
    assert world.client.attempts == before[0] and world.client.submitted == []
    assert world.kinds().count("decision") == 3                    # the three raised buys' own; no new one


def test_refresh_sends_no_probe_inside_30_minutes_and_one_after(world):
    _nothing_held_three_refused(world)
    code, out, _ = world.run("refresh", tick=1799 - 1)
    assert world.client.attempts == 3 and out["probe"]["outcome"] == "not_due" and out["probe"]["next_try"]
    assert code == 0 and "broker_refusing" in out
    world.client.attempts = 3
    code, out, _ = world.run("refresh", tick=1)                    # 30 minutes after the last refused send
    assert world.client.attempts == 4 and out["probe"]["outcome"] == "send_raised"


def test_the_probe_is_a_limit_buy_at_half_the_bid_with_a_cdt_probe_id(world):
    _nothing_held_three_refused(world)
    world.quote_answer = world.good_quote(bid="49995.77", ask="50000")
    world.client.exc = None                                      # Alpaca takes it
    code, out, _ = world.run("refresh", tick=1800)
    (sent,) = _probes(world)
    assert sent["type"] == "limit" and sent["side"] == "buy" and sent["time_in_force"] == "gtc"
    assert sent["symbol"] == "BTC/USD" and sent["limit_price"] == "24997.8"          # half of 49995.77, floored to 0.1
    assert sent["qty"] == "0.000401" or Decimal(sent["qty"]) * Decimal(sent["limit_price"]) >= 10
    assert Decimal(sent["qty"]) * Decimal(sent["limit_price"]) < Decimal("10.1")
    assert sent["client_order_id"].startswith("cdt-probe-2026-12-11-") and len(sent["client_order_id"]) <= 128
    assert "stop_price" not in sent
    (rec,) = _order_records(world)
    assert rec["probe"] is True and rec["type"] == "limit" and rec["limit_price"] == "24997.8"
    assert rec["order"]["side"] == "buy" and rec["order"]["order_type"] == "limit"


def test_an_accepted_probe_is_cancelled_at_once_ends_the_state_and_leaves_nothing(world):
    _nothing_held_three_refused(world)
    world.client.exc = None
    code, out, _ = world.run("status", tick=1)
    cash_before = out["cash"]
    code, out, _ = world.run("refresh", tick=1800)
    (sent,) = _probes(world)
    oid = out["probe"]["order_id"]
    assert code == 0 and out["probe"]["outcome"] == "accepted_cancelled" and world.client.cancelled == [oid]
    assert world.client.orders[oid].status.value == "canceled"
    acc, can = world.notes("probe_accepted"), world.notes("probe_cancelled")
    assert acc[0]["order_id"] == oid and can[0]["order_id"] == oid and not world.notes("probe_cancel_failed")
    msgs = world.msgs()
    assert msgs.index("probe_accepted") < msgs.index("probe_cancelled")
    assert "broker_refusing" not in out and "broker_refusing" not in out["pot"]["block_reasons"]
    code, st, _ = world.run("status")
    assert st["positions"] == [] and st["cash"] == cash_before and st["trades_today"] == 3 and "broker_refusing" not in st
    assert world.client.stops() == [] and [o for o in world.client.orders.values() if o.status.value == "accepted"] == []
    assert world.kinds().count("decision") == 3                    # the three buys' own; the probe has none
    assert world.notes("order_final") and world.notes("order_final")[-1]["status"] == "canceled"
    assert sent["client_order_id"] == acc[0]["client_order_id"]


def test_a_refused_probe_adds_one_to_the_count_and_moves_the_next_try_30_minutes_on(world):
    _nothing_held_three_refused(world)
    code, out, _ = world.run("refresh", tick=1800)
    assert world.client.attempts == 4 and out["probe"]["outcome"] == "send_raised"
    b = out["broker_refusing"]
    assert b["count"] == 4 and code == 0
    assert out["probe"]["broker_answer"]["http_status"] == 403 and out["probe"]["broker_answer"]["broker_code"] == 40310000
    note = [n for n in world.notes("submit outcome unknown") if n["client_order_id"].startswith("cdt-probe-")][0]
    assert note["http_status"] == 403 and note["broker_code"] == 40310000
    assert "request_id" in note and "broker_message" in note
    assert list(b["next_try"]["BTC/USD"]).count("probe") == 1
    code, out, _ = world.run("refresh", tick=1799)
    assert world.client.attempts == 4 and out["probe"]["outcome"] == "not_due"
    code, out, _ = world.run("refresh", tick=1)
    assert world.client.attempts == 5 and out["broker_refusing"]["count"] == 5


def test_a_failed_cancel_is_loud_and_the_next_refresh_retries_it_before_anything_else(world):
    _nothing_held_three_refused(world)
    world.client.exc = None
    world.client.raise_on_cancel = True
    code, out, _ = world.run("refresh", tick=1800)
    oid = out["probe"]["order_id"]
    assert code == 1 and out["probe"]["outcome"] == "accepted_cancel_failed"
    assert "PROBE NOT CANCELLED" in out["loud"] and oid in out["loud"]
    assert world.notes("probe_cancel_failed")[0]["order_id"] == oid and not world.notes("probe_cancelled")
    assert world.client.orders[oid].status.value == "accepted"
    world.client.raise_on_cancel = False
    n_before = len(world.records())
    code, out, _ = world.run("refresh", tick=60)
    assert world.client.orders[oid].status.value == "canceled" and len(_probes(world)) == 1
    assert out["probe_retry"]["outcome"] == "cancelled" and out["probe_retry"]["order_id"] == oid
    new = world.records()[n_before:]
    first = [r["payload"].get("msg") for r in new if r["kind"] == "note"][0]
    assert first == "cancel_requested"                              # the cancel is the first thing the run wrote
    assert world.notes("probe_cancelled")[-1]["order_id"] == oid and code == 0
    code, out, _ = world.run("refresh", tick=60)
    assert "probe_retry" not in out and world.client.cancelled.count(oid) == 2


def test_a_probe_already_cancelled_at_alpaca_counts_as_cancelled(world):
    _nothing_held_three_refused(world)
    world.client.exc = None
    real = world.client.cancel_order_by_id

    def cancel_then_raise(oid):
        real(oid)
        raise RuntimeError("already canceled")                         # a cancel Alpaca answers with an error
    world.client.cancel_order_by_id = cancel_then_raise
    code, out, _ = world.run("refresh", tick=1800)
    assert code == 0 and out["probe"]["outcome"] == "accepted_cancelled" and world.notes("probe_cancelled")


def test_a_probe_that_fills_before_the_cancel_is_a_real_fill_and_a_real_position_labelled_probe(world):
    _nothing_held_three_refused(world)
    world.client.exc = None
    real = world.client.cancel_order_by_id

    def fill_then_refuse(oid):
        o = world.client.orders[oid]
        o.status, o.filled_qty, o.filled_avg_price = NS(value="filled"), o.qty, "24997.8"
        real(oid)                                                      # raises: the order is final
    world.client.cancel_order_by_id = fill_then_refuse
    code, out, _ = world.run("refresh", tick=1800)
    assert out["probe"]["outcome"] == "accepted_filled" and "PROBE FILLED" in out["loud"] and code == 1
    fills = [r["payload"] for r in world.records() if r["kind"] == "fill" and r["payload"]["client_order_id"].startswith("cdt-probe-")]
    assert len(fills) == 1 and fills[0]["probe"] is True and fills[0]["side"] == "buy"
    assert world.notes("probe_filled") and not world.notes("probe_cancel_failed")
    code, st, _ = world.run("status")
    assert [p["symbol"] for p in st["positions"]] == ["BTC/USD"]
    code, out, _ = world.run("refresh", tick=60)
    assert "probe_retry" not in out                                    # a filled probe is not retried


def test_a_held_coin_sends_no_probe_the_stop_and_the_sell_are_their_own_probes(world):
    _held_without_stop(world)
    for _ in range(3):
        world.run("refresh", tick=300)
    n = world.client.attempts
    code, out, _ = world.run("refresh", tick=3600)
    assert out["probe"]["outcome"] == "coin_held" and _probes(world) == []
    assert world.client.attempts == n + 1                              # the stop's own probe, nothing else
    assert not _order_records(world)


def test_dust_is_not_a_held_coin_for_the_probe(world):
    _held_without_stop(world)
    for _ in range(3):
        world.run("refresh", tick=300)
    world.coins_answer = {"BTC/USD": coinlist.CoinSpec(Decimal("0.02"), Decimal("0.000001"), Decimal("0.1"))}
    world.quote_answer = world.good_quote(bid="1000", ask="1001")        # a cheap bid keeps the minimum order under the cap
    code, out, _ = world.run("refresh", tick=3600)
    assert out["probe"]["outcome"] == "accepted_cancelled" and len(_order_records(world)) == 1   # buys go through here


def test_no_bid_or_no_coin_spec_sends_no_probe_and_says_why(world):
    _nothing_held_three_refused(world)
    world.quote_answer = RuntimeError("no quote")
    code, out, _ = world.run("refresh", tick=1800)
    assert code == 0 and out["probe"]["outcome"] == "no_bid" and "bid" in out["probe"]["why"]
    world.quote_answer = {"symbol": "BTC/USD", "bid": Decimal(0), "ask": Decimal(1), "time": world.clock.t}
    code, out, _ = world.run("refresh", tick=1)
    assert out["probe"]["outcome"] == "no_bid"
    world.quote_answer = None
    world.coins_answer = RuntimeError("down")
    code, out, _ = world.run("refresh", tick=1)
    assert code == 0 and out["probe"]["outcome"] == "no_coin_spec"
    world.coins_answer = {"ETH/USD": SPEC}                              # BTC/USD is not on the list
    code, out, _ = world.run("refresh", tick=1)
    assert out["probe"]["outcome"] == "no_coin_spec"
    assert world.client.attempts == 3 and not _order_records(world)


def test_the_probe_goes_for_the_coin_of_the_last_refused_send_else_btc(world):
    world.coins_answer = {"BTC/USD": SPEC, "ETH/USD": SPEC}
    _refusing_client(world, only_sells=False)
    world.quote_answer = {"symbol": "ETH/USD", "bid": Decimal("2999"), "ask": Decimal("3000"), "time": world.clock.t}
    for _ in range(3):
        world.clock.advance(1)
        world.quote_answer["time"] = world.clock.t
        world.buy(symbol="ETH/USD", entry=3000, stop=2900.37, target=3200)
    assert world.client.attempts == 3
    code, out, _ = world.run("refresh", tick=1800)
    assert out["probe"]["symbol"] == "ETH/USD" and _order_records(world)[-1]["order"]["symbol"] == "ETH/USD"
    world.coins_answer = {"BTC/USD": SPEC}                              # ETH is no longer on the list
    code, out, _ = world.run("refresh", tick=1800)
    assert out["probe"]["symbol"] == "BTC/USD"


def test_the_probe_is_at_least_the_coins_minimum_order(world):
    world.coins_answer = {"BTC/USD": coinlist.CoinSpec(Decimal("0.0008"), Decimal("0.0001"), Decimal("0.1"))}
    _nothing_held_three_refused(world)
    world.client.exc = None
    world.run("refresh", tick=1800)
    (sent,) = _probes(world)
    assert sent["qty"] == "0.0008"                                      # $10 at 24997.5 is 0.0004: under the minimum


def test_the_probe_passes_the_stop_flag_like_any_buy(world):
    _nothing_held_three_refused(world)
    world.client.exc = None
    flag = world.tmp / "STOP"
    flag.write_text("x")
    world.deps.stop_path = flag
    code, out, _ = world.run("refresh", tick=1800)
    assert _probes(world) == [] and out["probe"]["outcome"] == "refused_by_adapter"
    ref = [r["payload"] for r in world.records() if r["kind"] == "refusal" and r["payload"].get("probe")]
    assert len(ref) == 1 and ref[0]["source"] == "stop"
    flag.unlink()


def test_the_probe_passes_the_governor_like_any_buy(world):
    _nothing_held_three_refused(world)
    world.client.exc = None
    world.config()                                                      # a copy of the config; the limits are the file's
    import dataclasses
    from engine import governor
    real = governor.check
    governor_seen = []

    def spy(order, state, limits):
        governor_seen.append(order)
        return real(order, {**state, "orders_today": limits["max_orders_per_day"]}, limits)
    import engine.alpaca_adapter as adapter
    adapter.check = spy
    try:
        code, out, _ = world.run("refresh", tick=1800)
    finally:
        adapter.check = real
    assert governor_seen[-1]["order_type"] == "limit" and "stop_price" not in governor_seen[-1]
    assert _probes(world) == [] and out["probe"]["outcome"] == "refused_by_adapter"


def test_a_probe_is_never_an_entry_no_trade_no_position_in_the_day_report(world):
    _nothing_held_three_refused(world)
    world.client.exc = None
    world.run("refresh", tick=1800)
    from engine.cryptotrade import report
    cfg = cconfig.load()
    rep = report.build_report(world.records(), cfg, NOW.date(), {}, {}, {}, None)
    assert rep["trades"] == [] and rep["fills"] == 0 and rep["probes"] == 1
    assert rep["pot"]["open_positions"] == []


def test_probe_notes_carry_the_pots_broker_key_and_no_credential(world):
    _nothing_held_three_refused(world)
    world.client.exc = None
    world.run("refresh", tick=1800)
    for r in world.records():
        if r["kind"] == "note" and str(r["payload"].get("msg", "")).startswith("probe_"):
            assert r["payload"]["broker"] == "alpaca_paper_cdt"
    assert "dummy-secret" not in json.dumps(world.records())


# ---- chunk 37.23, review fix 1: the probe clock holds for every probe attempt, whatever its outcome ----------------------

def _governor_refuses(monkeypatch):
    import engine.alpaca_adapter as adapter
    real = adapter.check
    monkeypatch.setattr(adapter, "check", lambda o, s, l: real(o, {**s, "orders_today": l["max_orders_per_day"]}, l))


def _attempt_then_clock(world, attempts_after_first):
    code, out, _ = world.run("refresh", tick=1800)
    assert out["probe"]["outcome"] != "not_due"
    code, out, _ = world.run("refresh", tick=600)                      # 10 minutes later: inside the 30
    assert out["probe"]["outcome"] == "not_due" and len(_probe_attempts(world)) == attempts_after_first
    code, out, _ = world.run("refresh", tick=1199)
    assert out["probe"]["outcome"] == "not_due"
    code, out, _ = world.run("refresh", tick=1)                        # 30 minutes after the attempt
    assert out["probe"]["outcome"] != "not_due" and len(_probe_attempts(world)) == attempts_after_first + 1
    return out


def _probe_attempts(world):
    return [r for r in world.records() if r["payload"].get("probe") is True and r["kind"] in ("order", "refusal")]


def test_a_governor_refused_probe_holds_the_30_minute_clock(world, monkeypatch):
    _nothing_held_three_refused(world)
    world.client.exc = None
    _governor_refuses(monkeypatch)
    out = _attempt_then_clock(world, 1)
    assert out["probe"]["outcome"] == "refused_by_adapter" and world.client.submitted == []


def test_a_stop_flag_refused_probe_holds_the_30_minute_clock(world):
    _nothing_held_three_refused(world)
    world.client.exc = None
    flag = world.tmp / "STOP"
    flag.write_text("x")
    world.deps.stop_path = flag
    out = _attempt_then_clock(world, 1)
    assert out["probe"]["outcome"] == "refused_by_adapter"


def test_a_probe_alpaca_rejects_at_once_holds_the_30_minute_clock(world):
    _nothing_held_three_refused(world)
    world.client.exc = None
    real = world.client.submit_order

    def reject(order_data):
        o = real(order_data)
        o.status = NS(value="rejected")
        return o
    world.client.submit_order = reject
    code, out, _ = world.run("refresh", tick=1800)
    assert len(_probes(world)) == 1
    code, out, _ = world.run("refresh", tick=600)
    assert out["probe"]["outcome"] == "not_due" and len(_probes(world)) == 1
    assert out["probe"]["next_try"] > out["fetched_at"]
    code, out, _ = world.run("refresh", tick=1200)
    assert len(_probes(world)) == 2


def test_not_due_next_try_is_30_minutes_after_the_latest_probe_attempt(world, monkeypatch):
    _nothing_held_three_refused(world)
    world.client.exc = None
    _governor_refuses(monkeypatch)
    world.run("refresh", tick=1800)
    attempt = [r for r in world.records() if r["payload"].get("probe") is True][-1]["ts_utc"]
    code, out, _ = world.run("refresh", tick=60)
    from datetime import datetime as dt
    want = dt.fromisoformat(attempt) + timedelta(minutes=30)
    assert dt.fromisoformat(out["probe"]["next_try"]) == want


# ---- chunk 37.23, review fix 2: the probe is capped at PROBE_MAX_USD ------------------------------------------------------

BIG = coinlist.CoinSpec(Decimal("0.02"), Decimal("0.001"), Decimal("0.1"))      # minimum 0.02 coin: $500 at 24997.5


def _eth_refused(world, eth_spec, btc_spec=SPEC):
    world.coins_answer = {"BTC/USD": btc_spec, "ETH/USD": eth_spec}
    world.quote_answer = {"symbol": "ETH/USD", "bid": Decimal("2999"), "ask": Decimal("3000"), "time": world.clock.t}
    _refusing_client(world, only_sells=False)
    for _ in range(3):
        world.clock.advance(1)
        world.quote_answer["time"] = world.clock.t
        world.buy(symbol="ETH/USD", entry=3000, stop=2900.37, target=3200)
    assert world.client.attempts == 3
    world.quote_answer = None                                            # the default quote: BTC at 49995


def test_the_probe_cap_is_20_dollars():
    assert cli.PROBE_MAX_USD == Decimal(20)


def test_a_coin_whose_minimum_makes_the_probe_too_large_falls_back_to_btc(world):
    world.coins_answer = {"BTC/USD": SPEC, "ETH/USD": BIG}
    _eth_refused(world, BIG)
    before = len(world.records())
    code, out, _ = world.run("refresh", tick=1800)
    assert code == 0 and out["probe"]["symbol"] == "BTC/USD" and out["probe"]["outcome"] == "send_raised"
    assert out["probe"]["fell_back_from"] == "ETH/USD"
    assert Decimal(out["probe"]["notional_usd"]) <= 20
    assert _order_records(world)[-1]["order"]["symbol"] == "BTC/USD"


def test_when_btc_is_over_the_cap_too_nothing_is_sent_and_no_record_is_written(world):
    _eth_refused(world, BIG, btc_spec=BIG)
    before = (world.client.attempts, len(_probe_attempts(world)), len(world.records()))
    code, out, _ = world.run("refresh", tick=1800)
    p = out["probe"]
    assert code == 0 and p["outcome"] == "probe_too_large" and p["symbol"] == "ETH/USD"
    assert Decimal(p["notional_usd"]) > 20 and p["max_usd"] == "20" and p["why"] and p["fallback"]["symbol"] == "BTC/USD"
    assert world.client.attempts == before[0] and len(_probe_attempts(world)) == before[1]
    assert not [r for r in world.records()[before[2]:] if r["kind"] in ("order", "refusal")]
    code, out, _ = world.run("refresh", tick=1)                          # no clock held: it is tried again at once
    assert out["probe"]["outcome"] == "probe_too_large"


def test_a_probe_just_within_the_cap_is_sent(world):
    world.coins_answer = {"BTC/USD": coinlist.CoinSpec(Decimal("0.0008"), Decimal("0.0001"), Decimal("0.1"))}
    _nothing_held_three_refused(world)
    code, out, _ = world.run("refresh", tick=1800)           # 0.0008 x 24997.5 = 19.998
    assert out["probe"]["outcome"] == "send_raised" and Decimal(out["probe"]["notional_usd"]) <= 20


# ---- chunk 37.23, review fix 3: a probe open at Alpaca that the ledger does not list is cancelled too ---------------------

def _count_open_order_reads(world):
    world.client.list_reads = 0
    real = world.client.get_orders

    def counted(filter=None):
        world.client.list_reads += 1
        return real(filter=filter)
    world.client.get_orders = counted


def test_a_raised_probe_that_alpaca_took_is_found_open_and_cancelled_on_the_next_refresh(world):
    _nothing_held_three_refused(world)
    raw = Client.submit_order.__get__(world.client)           # the fake's own submit, which stores the order
    def taken_then_raise(order_data):
        raw(order_data)
        raise Err403()
    world.client.submit_order = taken_then_raise
    code, out, _ = world.run("refresh", tick=1800)
    assert out["probe"]["outcome"] == "send_raised"
    (oid,) = [o.id for o in world.client.orders.values() if o.client_order_id.startswith("cdt-probe-")]
    assert world.client.orders[oid].status.value == "accepted"
    assert not world.notes("probe_accepted")
    _count_open_order_reads(world)
    code, out, _ = world.run("refresh", tick=60)
    assert world.client.list_reads >= 1                       # the one extra read of open orders
    assert world.client.orders[oid].status.value == "canceled" and world.client.cancelled == [oid]
    assert out["probe_retry"]["order_id"] == oid and out["probe_retry"]["outcome"] == "cancelled"
    msgs = world.msgs()
    assert msgs.index("probe_accepted") < msgs.index("probe_cancelled")
    assert world.notes("probe_accepted")[0]["order_id"] == oid
    assert "broker_refusing" not in out                         # an accepted order ends the state
    reads = world.client.list_reads
    code, out, _ = world.run("refresh", tick=60)                # settled now: nothing more to read or cancel
    assert world.client.list_reads == reads and "probe_retry" not in out


def test_a_failed_open_orders_read_changes_nothing_else_and_is_said(world):
    _nothing_held_three_refused(world)
    raw = Client.submit_order.__get__(world.client)

    def taken_then_raise(order_data):
        raw(order_data)
        raise Err403()
    world.client.submit_order = taken_then_raise
    world.run("refresh", tick=1800)
    world.client.get_orders = lambda filter=None: (_ for _ in ()).throw(RuntimeError("boom"))
    code, out, _ = world.run("refresh", tick=60)
    assert code == 0 and out["outcome"] == "refreshed"
    assert out["probe_open_read"] == {"ok": False, "error_type": "AdapterError"}
    assert "probe_retry" not in out and out["probe"]["outcome"] == "not_due"
    assert "broker_refusing" in out and not world.notes("probe_accepted")


def test_no_extra_read_of_open_orders_for_an_accepted_probe(world):
    _nothing_held_three_refused(world)
    _count_open_order_reads(world)
    world.client.exc = None
    world.run("refresh", tick=1800)                             # an accepted probe, cancelled at once
    world.run("refresh", tick=60)
    assert world.client.list_reads == 0


def test_no_open_orders_read_at_all_without_any_probe(world):
    _nothing_held_three_refused(world)
    _count_open_order_reads(world)
    world.run("refresh", tick=60)
    assert world.client.list_reads == 0


# ---- spec 42.4: a refusal over a number carries facts and the order's size ---------------------------------------------

def _last_refusal(world):
    return [r for r in world.records() if r["kind"] == "refusal"][-1]["payload"]


def test_a_sizing_refusal_carries_its_fact_and_the_order_size(world):
    from ledger_fields import drop_added_fields
    world.coins_answer = {"BTC/USD": coinlist.CoinSpec(Decimal("0.02"), Decimal("0.000001"), Decimal("0.1"))}
    code, out = world.buy()
    _no_send(world, code, out, "below_min_order_size")
    p = _last_refusal(world)
    (f,) = p["facts"]
    cfgd = yaml.safe_load((ROOT / "config" / "crypto_daytrade.yaml").read_text(encoding="utf-8"))
    assert f["code"] == "below_min_order_size" and f["unit"] == "usd"
    assert f["limit_key"] in ("risk_per_trade_pct", "max_position_pct") and f["limit"] == cfgd[f["limit_key"]]
    assert f["measured"] == pytest.approx(0.02 * p["order_size"]["est_price"]) and f["cap"] < f["measured"]
    assert p["order_size"]["symbol"] == "BTC/USD" and p["order_size"]["side"] == "buy" and p["order_size"]["qty"] == 0.0
    assert set(drop_added_fields({"kind": "refusal", "payload": p})["payload"]) == {
        "source", "broker", "command", "dry", "reasons", "codes", "decision"}


def test_a_governor_refusal_carries_the_governors_facts_and_the_order_size(world, tmp_path):
    lim = yaml.safe_load((ROOT / "config" / "limits.yaml").read_text(encoding="utf-8"))
    lim["blocked_symbols"] = ["BTC"]
    p = tmp_path / "limits.yaml"
    p.write_text(yaml.safe_dump(lim), encoding="utf-8")
    world.deps.limits_path = p
    code, out = world.buy()
    _no_send(world, code, out, "governor")
    rec = _last_refusal(world)
    assert "blocked_symbol" in [f["code"] for f in rec["facts"]]
    size = rec["order_size"]
    assert size["symbol"] == "BTC/USD" and size["side"] == "buy" and size["qty"] > 0
    assert size["notional_usd"] == pytest.approx(size["qty"] * size["est_price"])


def test_a_refusal_with_no_number_carries_no_facts(world):
    world.quote_answer = world.good_quote(age=61)
    _no_send(world, *world.buy(), "quote_stale")
    rec = _last_refusal(world)
    assert "facts" not in rec and "order_size" not in rec


def test_a_sent_buy_is_unchanged_by_the_facts(world):
    code, out = world.buy()
    assert code == 0 and len(world.client.submitted) == 2
    assert all("facts" not in r["payload"] and "order_size" not in r["payload"] for r in world.records())

# ---- 42.7 (A7): a resting stop's order record carries why ---------------------------------------------------------
import uuid as _uuid  # noqa: E402

sys.path.insert(0, str(ROOT / "tests"))
from ledger_fields import drop_added_fields  # noqa: E402


def _stop_orders(world):
    return [r["payload"] for r in world.records() if r["kind"] == "order" and r["payload"].get("sent_as") == "stop_limit"]


def test_42_7_the_stop_order_record_carries_why_with_the_decisions_stop_and_the_parent(world):
    code, out = world.buy()
    assert code == 0
    (rec,) = _stop_orders(world)
    assert rec["why"] == {"kind": "stop", "rule": "the decision's stop, resting as a stop-limit sell",
                          "at": cli._stamp(world.clock.t), "stop_price": 49000.37,
                          "parent_client_order_id": out["client_order_id"], "source": "crypto_order"}
    assert rec["client_order_id"] == out["client_order_id"] + "-stop"


def test_42_7_a_stop_put_back_by_refresh_carries_why_too(world):
    assert world.buy()[0] == 0
    world.client.orders["o-2"].status = NS(value="canceled")
    assert world.run("refresh")[0] == 0
    first, second = _stop_orders(world)
    assert second["why"]["kind"] == "stop" and second["why"]["stop_price"] == 49000.37
    assert second["why"]["parent_client_order_id"] == first["why"]["parent_client_order_id"]


def test_42_7_without_why_the_request_the_records_and_their_order_are_the_same(tmp_path, clock, monkeypatch):
    monkeypatch.setattr(cli, "uuid", NS(uuid4=lambda: _uuid.UUID(int=7)))
    runs = []
    for name, strip in (("with", False), ("without", True)):
        (tmp_path / name).mkdir()
        w = World(tmp_path / name, clock)
        clock.t = NOW
        if strip:
            monkeypatch.setattr(cli, "_stop_why", lambda *a: None)
        assert w.buy()[0] == 0
        runs.append((w.client.submitted, w.records()))
    (sent_a, recs_a), (sent_b, recs_b) = runs
    assert sent_a == sent_b and [r["kind"] for r in recs_a] == [r["kind"] for r in recs_b]
    assert any("why" in r["payload"] for r in recs_a) and not any("why" in r["payload"] for r in recs_b)
    strip_hash = lambda rs: [{k: v for k, v in r.items() if k not in ("hash", "prev_hash")} for r in rs]  # noqa: E731
    assert strip_hash(drop_added_fields(recs_a)) == strip_hash(recs_b)      # the chain hash covers the added field

# ---- spec 42, chunk 42.9 (A9): hold add -------------------------------------------------------------------------------

def _hold_args(world, symbol="BTC/USD", reason="Holding above the hourly high; the stop stands."):
    t = (world.clock.t - timedelta(minutes=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return ["hold", "add", "--symbol", symbol, "--reason", reason, "--input", "bars", "BTC/USD 5Min", t,
            "--input", "quote", "BTC/USD quote", t]


def _hold_refused(res, world, *codes):
    code, out, _ = res
    assert code == 1 and out["outcome"] == "refused" and out["written"] is False and out["sent"] is False
    for c in codes:
        assert c in out["codes"], (c, out["codes"], out["reasons"])
    assert out["record_written"] is False and "refusal" not in world.kinds()
    assert world.client.submitted == [] and world.client.cancelled == [] and world.built == 0


def _holds(world):
    return world.notes("agent_hold")


def test_hold_add_writes_one_note_and_nothing_else(world):
    _hold(world, "BTC/USD", "0.01")
    before = len(world.records())
    code, out, _ = world.run(*_hold_args(world))
    assert code == 0 and out["outcome"] == "recorded" and out["written"] is True and out["sent"] is False
    new = world.records()[before:]
    assert [r["kind"] for r in new] == ["note"]
    p = new[0]["payload"]
    assert p["msg"] == "agent_hold" and p["source"] == "crypto_order" and p["broker"] == "alpaca_paper_cdt"
    assert p["symbol"] == "BTC/USD" and p["reason"].startswith("Holding") and p["at"] == out["at"]
    assert float(p["qty_held"]) > 0 and [i["kind"] for i in p["inputs"]] == ["bars", "quote"]
    assert world.built == 0 and world.client.submitted == [] and world.client.cancelled == []
    assert ledger_mod.Ledger(world.ledger_path).verify()


def test_a_hold_for_a_coin_the_pot_does_not_hold_is_refused_and_writes_nothing(world):
    _hold(world, "BTC/USD", "0.01")
    n = len(world.records())
    _hold_refused(world.run(*_hold_args(world, symbol="ETH/USD")), world, "not_held")
    assert len(world.records()) == n


def test_a_hold_with_a_broken_ledger_is_refused_and_writes_nothing(world):
    _hold(world, "BTC/USD", "0.01")
    lines = world.ledger_path.read_text(encoding="utf-8").splitlines()
    lines[0] = lines[0].replace("BTC", "BTD")
    world.ledger_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    before = world.ledger_path.read_bytes()
    _hold_refused(world.run(*_hold_args(world)), world, "ledger_unreadable")
    assert world.ledger_path.read_bytes() == before


def test_a_second_hold_inside_the_gap_is_refused_and_one_after_it_is_written(world):
    _hold(world, "BTC/USD", "0.01")
    assert world.run(*_hold_args(world))[0] == 0
    n = len(world.records())
    _hold_refused(world.run(*_hold_args(world), tick=60 * 29), world, "hold_gap")
    assert len(world.records()) == n
    code, out, _ = world.run(*_hold_args(world), tick=120)
    assert code == 0 and out["holds_today"] == 2 and len(_holds(world)) == 2


def test_the_cap_refuses_the_next_note_and_the_gap_is_per_coin(world):
    _hold(world, "BTC/USD", "0.01")
    _hold(world, "ETH/USD", "0.5", price="3000")
    world.config(hold_notes_per_session=2, hold_gap_minutes=1)
    assert world.run(*_hold_args(world, "BTC/USD"))[0] == 0
    assert world.run(*_hold_args(world, "ETH/USD"), tick=1)[0] == 0         # another coin: no gap between them
    n = len(world.records())
    _hold_refused(world.run(*_hold_args(world, "BTC/USD"), tick=120), world, "hold_cap")
    assert len(world.records()) == n


def test_from_flat_from_on_a_hold_is_refused(world):
    _hold(world, "BTC/USD", "0.01")
    world.clock.t = datetime(2026, 12, 11, 23, 55, tzinfo=UTC)
    _hold_refused(world.run(*_hold_args(world), tick=1), world, "flatten_hold")


def test_a_bad_reason_or_input_is_refused(world):
    _hold(world, "BTC/USD", "0.01")
    _hold_refused(world.run(*_hold_args(world, reason="  ")), world, "decision_invalid")
    _hold_refused(world.run("hold", "add", "--symbol", "BTC/USD", "--reason", "keep"), world, "decision_invalid")
    _hold_refused(world.run("hold", "add", "--symbol", "BTC/USD", "--reason", "keep", "--input", "tea", "x",
                            "2026-12-11T13:00:00Z"), world, "decision_invalid")


def test_a_hold_builds_no_broker_and_an_unreadable_config_refuses(world):
    _hold(world, "BTC/USD", "0.01")
    assert world.run(*_hold_args(world))[0] == 0 and world.built == 0
    world.deps.config_path = world.tmp / "missing.yaml"
    _hold_refused(world.run(*_hold_args(world), tick=3600), world, "config_unreadable")


def test_the_crypto_hold_keys_are_in_the_config_and_must_be_positive_whole_numbers(tmp_path):
    c = cconfig.load()
    assert (c.hold_gap_minutes, c.hold_notes_per_session) == (30, 12)
    raw = yaml.safe_load((ROOT / "config" / "crypto_daytrade.yaml").read_text(encoding="utf-8"))
    for k, v in (("hold_gap_minutes", 0), ("hold_notes_per_session", 2.5), ("hold_gap_minutes", True)):
        r = dict(raw)
        r[k] = v
        p = tmp_path / "c.yaml"
        p.write_text(yaml.safe_dump(r), encoding="utf-8")
        with pytest.raises(cconfig.CryptoTradeConfigError):
            cconfig.load(p)


def test_the_hold_line_is_dropped_by_the_old_lines_helper(world):
    from tests.ledger_fields import drop_added_fields
    _hold(world, "BTC/USD", "0.01")
    base = world.records()
    world.run(*_hold_args(world))
    assert [r["payload"] for r in drop_added_fields(world.records())] == [r["payload"] for r in base]
