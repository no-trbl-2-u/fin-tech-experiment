"""Spec 37, chunk 37.7 (A7): a job flattens the crypto pot at 23:55 UTC without the trading session.

Fake clients only: no network, no keys, nothing is ever sent to Alpaca. The real adapter runs on a stateful fake
account (orders, fills) and writes a real ledger; the clock, the coin list and the sleep are injected."""
import io
import json
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import alpaca_adapter as aa  # noqa: E402
from engine import ledger as ledger_mod  # noqa: E402
from engine.cryptotrade import coins as ccoins  # noqa: E402
from engine.cryptotrade import config as cconfig  # noqa: E402
import crypto_flatten as fl  # noqa: E402

UTC = timezone.utc
CFG = cconfig.load()
ENV = {"APCA_API_KEY_ID": "dummy-id-for-tests", "APCA_API_SECRET_KEY": "dummy-secret-for-tests"}
KEEP = 1 - Decimal(str(CFG.fee_taker_bps)) / 10000
SPECS = {"BTC/USD": ccoins.CoinSpec(Decimal("0.0001"), Decimal("0.000001"), Decimal("1")),
         "ETH/USD": ccoins.CoinSpec(Decimal("0.001"), Decimal("0.0001"), Decimal("0.1")),
         "SOL/USD": ccoins.CoinSpec(Decimal("0.01"), Decimal("0.01"), Decimal("0.01"))}


def at(hh, mm=0, ss=0, day=11):
    return datetime(2026, 12, day, hh, mm, ss, tzinfo=UTC)


def net_of(q):
    """What the adapter counts as held from a buy of q coins (the fee in the coin, floored to 9 places)."""
    return (Decimal(q) * KEEP).quantize(Decimal("1e-9"), rounding="ROUND_DOWN")


def _order(coid, oid, symbol, side, qty, status="new", filled=0, avg=None, typ="market", stop=None, limit=None):
    return NS(id=oid, client_order_id=coid, status=NS(value=status), side=NS(value=side), qty=str(qty),
              filled_qty=str(filled), filled_avg_price=None if avg is None else str(avg), symbol=symbol,
              legs=None, group_id=None, group_role=None, type=NS(value=typ), stop_price=stop, limit_price=limit,
              asset_class=NS(value="crypto" if "/" in symbol else "us_equity"))


class Account:
    """Stands in for alpaca's TradingClient. An open sell reserves the coins it sells: a sell over what is free
    raises, as Alpaca refuses it."""

    def __init__(self):
        self.orders, self.events, self.submitted, self.cancelled = [], [], [], []
        self.fill_on_cancel, self.never_cancels = set(), set()
        self.sell_mode = "fill"          # fill | pending | raise
        self.list_boom = None
        self.positions_boom = None
        self.available_override = {}
        self.sell_price = "100"
        self._n = 0

    def _id(self, p):
        self._n += 1
        return f"{p}-{self._n}"

    def buy(self, symbol="BTC/USD", qty="0.01", avg="50000", coid=None):
        o = _order(coid or f"cdt-2026-12-11-b-{self._id('c')}", self._id("b"), symbol, "buy", qty, "filled", qty, avg)
        self.orders.append(o)
        return o

    def foreign(self, symbol="AAA", coid="dt-2026-12-11-1-x", side="buy", qty=5, status="new", filled=0, avg=None):
        o = _order(coid, self._id("f"), symbol, side, qty, status, filled, avg, typ="limit")
        self.orders.append(o)
        return o

    def free(self, symbol):
        held = Decimal(0)
        for o in self.orders:
            if o.symbol != symbol:
                continue
            q, f = Decimal(o.qty), Decimal(o.filled_qty)
            if o.side.value == "buy":
                held += f
            else:
                held -= f if o.status.value in aa.FINAL_STATUSES else q
        return held

    # -- the client interface the adapter uses
    def get_account(self):
        return NS(equity="2000", cash="2000", last_equity="2000")

    def get_all_positions(self):
        """What Alpaca would list: the crypto coins held (the free figure of every order), as a position each."""
        if self.positions_boom:
            raise self.positions_boom
        out = []
        for sym in sorted({o.symbol for o in self.orders}):
            q = self.free(sym)
            if q > 0:
                out.append(NS(symbol=sym.replace("/", ""), asset_class=NS(value="crypto"), qty=format(q, "f"),
                              qty_available=format(self.available_override.get(sym, q), "f")))
        return out

    def get_orders(self, filter=None):
        if self.list_boom:
            raise self.list_boom
        return list(self.orders)

    def _find(self, oid):
        return next(o for o in self.orders if o.id == oid)

    def get_order_by_id(self, oid, filter=None):
        return self._find(oid)

    def get_order_by_client_id(self, coid):
        return next(o for o in self.orders if o.client_order_id == coid)

    def cancel_order_by_id(self, oid):
        self.events.append(("cancel", oid))
        self.cancelled.append(oid)
        o = self._find(oid)
        if oid in self.fill_on_cancel:       # the stop filled first: Alpaca refuses the cancel
            o.status, o.filled_qty, o.filled_avg_price = NS(value="filled"), o.qty, "49000"
            raise RuntimeError("422 order is not cancelable")
        o.status = NS(value="pending_cancel" if oid in self.never_cancels else "canceled")

    def submit_order(self, order_data):
        f = order_data
        self.events.append(("submit", f["client_order_id"]))
        self.submitted.append(f)
        sym, qty = f["symbol"], Decimal(f["qty"])
        if f["type"] == "stop_limit":
            o = _order(f["client_order_id"], self._id("s"), sym, "sell", f["qty"], typ="stop_limit",
                       stop=f["stop_price"], limit=f["limit_price"])
            self.orders.append(o)
            return o
        if self.sell_mode == "raise" or qty > self.free(sym):
            raise RuntimeError("insufficient balance")
        if self.sell_mode == "pending":
            o = _order(f["client_order_id"], self._id("m"), sym, "sell", f["qty"], status="accepted")
        else:
            o = _order(f["client_order_id"], self._id("m"), sym, "sell", f["qty"], "filled", f["qty"],
                       self.sell_price)
        self.orders.append(o)
        return o


class World:
    def __init__(self, tmp_path):
        self.tmp = tmp_path
        self.ledger_path = tmp_path / "cdt-ledger.jsonl"
        self.acct = Account()
        self.now = at(23, 55)
        self.specs = dict(SPECS)
        self.built, self.sleeps = 0, []
        self.stop_path = tmp_path / "NOSTOP"
        self.coins_boom = None
        self.deps = fl.Deps(now=lambda: self.now, make_broker=self._broker, coins=self._coins,
                            sleep=self.sleeps.append, stop_path=self.stop_path)

    def _broker(self, ledger, limits, cfg, stop_path):
        self.built += 1
        br = aa.AlpacaPaperBroker(ledger, limits, cfg.pot_usd, paper=True, client=self.acct, env=ENV,
                                  stop_path=stop_path, broker_name=cfg.broker)
        br._filter_builder = lambda **k: NS(**k)
        br._crypto_builder = lambda f: dict(f)
        return br

    def _coins(self, broker, cfg):
        if self.coins_boom:
            raise self.coins_boom
        return self.specs

    def seed_stop(self, symbol="BTC/USD", qty=None, buy_qty="0.01", stop="49000", limit="48500"):
        """A filled buy and the resting stop-limit the order script would have placed, through the real adapter."""
        self.acct.buy(symbol, buy_qty)
        qty = qty or net_of(buy_qty)
        br = self._broker(ledger_mod.Ledger(self.ledger_path), __import__("engine.governor", fromlist=["x"])
                          .load_limits(cconfig.LIMITS_PATH), CFG, self.stop_path)
        self.built -= 1
        n = len([o for o in self.acct.orders if o.client_order_id.startswith("cdt-")])
        r = br.submit_crypto_stop_limit_sell(symbol, qty, stop, limit, f"cdt-2026-12-11-s-{n}")
        assert not isinstance(r, aa.Rejection)
        return self.acct.orders[-1]

    def run(self, *args):
        buf = io.StringIO()
        code = fl.main(list(args) + ["--ledger", str(self.ledger_path)], env=ENV, out=buf, deps=self.deps)
        return code, json.loads(buf.getvalue())

    def records(self):
        return list(ledger_mod.Ledger(self.ledger_path)) if self.ledger_path.exists() else []

    def of(self, kind):
        if kind in ("flatten_run", "stop_cancelled"):     # engine/ledger.py has no such kinds: they are notes
            return [r["payload"] for r in self.records() if r["kind"] == "note" and r["payload"].get("msg") == kind]
        return [r["payload"] for r in self.records() if r["kind"] == kind]


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


# ---- the window --------------------------------------------------------------------------------------------------

def test_before_23_55_it_says_too_early_and_touches_nothing(world):
    world.seed_stop()
    n = len(world.records())
    for t in (at(22, 0), at(13, 0), at(23, 54, 59)):
        world.now = t
        code, out = world.run()
        assert code == 0 and out["outcome"] == "too_early" and out["flat_from"] == "23:55", t
    assert world.acct.cancelled == [] and len(world.acct.submitted) == 1      # only the seeded stop
    assert len(world.records()) == n and world.built == 0


def test_at_23_55_and_up_to_23_59_59_it_acts(world):
    for t in (at(23, 55), at(23, 59, 59)):
        w = World(world.tmp / f"w{t.second}")
        w.tmp.mkdir()
        w.ledger_path = w.tmp / "l.jsonl"
        w.seed_stop()
        w.now = t
        code, out = w.run()
        assert code == 0 and out["outcome"] == "flattened" and out["phase"] == "act", t


def test_after_midnight_it_only_looks_flat(world):
    world.now = at(0, 5, day=12)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flat" and out["phase"] == "look"
    assert world.acct.events == [] and world.records() == []


def test_after_midnight_it_reports_what_is_left_and_exits_1_without_sending(world):
    world.seed_stop()
    world.acct.buy("ETH/USD", "1.5")
    n = len(world.records())
    world.now = at(0, 5, day=12)
    code, out = world.run()
    assert code == 1 and out["outcome"] == "left_open" and out["phase"] == "look" and out["codes"] == ["left_open"]
    assert [o["symbol"] for o in out["left"]["orders"]] == ["BTC/USD"]
    assert out["left"]["positions"] == {"BTC/USD": "0.009975", "ETH/USD": "1.4962"}
    assert world.acct.cancelled == [] and len(world.acct.submitted) == 1 and len(world.records()) == n


def test_the_look_window_ends_at_session_start(world):
    world.seed_stop()
    world.now = at(12, 59, day=12)
    assert world.run()[1]["outcome"] == "left_open"
    world.now = at(13, 0, day=12)
    assert world.run()[1]["outcome"] == "too_early"


# ---- cancel, then sell ----------------------------------------------------------------------------------------------

def test_the_stop_is_cancelled_and_confirmed_before_the_coin_is_sold(world):
    stop = world.seed_stop()
    world.acct.events.clear()
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened" and out["sent"] is True
    assert [e[0] for e in world.acct.events] == ["cancel", "submit"]
    assert world.acct.events[0] == ("cancel", stop.id)
    sent = world.acct.submitted[-1]
    assert sent["type"] == "market" and sent["side"] == "sell" and sent["symbol"] == "BTC/USD"
    assert re.fullmatch(r"cdt-2026-12-11-f-1-[0-9a-f-]{36}", sent["client_order_id"])
    assert out["cancelled"] == [stop.id] and out["left"] == {"orders": [], "positions": {}, "dust": {}}
    notes = [p["msg"] for p in world.of("note")]
    assert "cancel_requested" in notes and "cancel_confirmed" in notes
    assert world.of("stop_cancelled") == [{"msg": "stop_cancelled", "broker": "alpaca_paper_cdt", "symbol": "BTC/USD",
                                           "order_id": stop.id}]


def test_a_cancel_that_takes_a_while_is_polled_not_assumed(world):
    world.seed_stop()
    world.acct.never_cancels = set()
    real = world.acct.cancel_order_by_id

    def slow(oid):
        real(oid)
        world.acct._find(oid).status = NS(value="pending_cancel")
        reads = []
        orig = world.acct.get_order_by_id

        def get(o, filter=None):
            reads.append(o)
            if len(reads) >= 3:
                world.acct._find(oid).status = NS(value="canceled")
            return orig(o, filter)
        world.acct.get_order_by_id = get
    world.acct.cancel_order_by_id = slow
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened"
    assert world.sleeps[:2] == [fl.CANCEL_SECONDS] * 2


def test_the_pots_ledger_balances_after_the_flatten(world):
    world.seed_stop()
    world.run()
    fills = world.of("fill")
    assert len(fills) == 1 and fills[0]["side"] == "sell" and fills[0]["client_order_id"].startswith("cdt-")
    assert Decimal(str(fills[0]["qty"])) == Decimal("0.009975")


def test_flatten_run_record(world):
    stop = world.seed_stop()
    world.run()
    rec = world.of("flatten_run")
    assert len(rec) == 1
    r = rec[0]
    assert r["broker"] == "alpaca_paper_cdt" and r["outcome"] == "flattened" and r["at"] == "2026-12-11T23:55:00Z"
    assert r["cancelled"] == [stop.id] and r["sold"][0]["symbol"] == "BTC/USD" and r["sold"][0]["qty"] == "0.009975"
    assert r["left"] == {"orders": [], "positions": {}, "dust": {}}
    json.dumps(r)


def test_a_second_run_finds_nothing_and_does_nothing(world):
    world.seed_stop()
    assert world.run()[0] == 0
    n, sent = len(world.records()), len(world.acct.submitted)
    world.now = at(23, 58)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "nothing_to_do"
    assert len(world.records()) == n and len(world.acct.submitted) == sent


# ---- a stop that filled during the cancel ------------------------------------------------------------------------------

def test_a_stop_that_filled_during_the_cancel_is_a_fill_and_nothing_is_sold_twice(world):
    stop = world.seed_stop()
    world.acct.fill_on_cancel = {stop.id}
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened"
    assert out["cancelled"] == [] and out["sold"] == [] and out["not_cancelled_final"] == [
        {"order_id": stop.id, "status": "filled"}]
    assert len([s for s in world.acct.submitted if s["type"] == "market"]) == 0
    fills = world.of("fill")
    assert len(fills) == 1 and fills[0]["client_order_id"] == stop.client_order_id and fills[0]["side"] == "sell"
    assert world.of("stop_cancelled") == []


def test_a_cancel_that_never_lands_leaves_the_coin_unsold_and_loud(world):
    stop = world.seed_stop()
    world.acct.never_cancels = {stop.id}
    code, out = world.run()
    assert code == 1 and out["outcome"] == "left_open" and out["codes"] == ["left_open"]
    assert out["cancel_failed"][0]["order_id"] == stop.id
    assert out["sell_failed"][0]["symbol"] == "BTC/USD"
    assert [s for s in world.acct.submitted if s["type"] == "market"] == []
    assert out["left"]["orders"] and out["left"]["positions"] == {"BTC/USD": "0.009975"}
    assert world.of("flatten_run")[0]["outcome"] == "left_open"


# ---- dust and fractions -------------------------------------------------------------------------------------------------

def test_a_coin_below_its_minimum_order_size_is_dust_not_an_error(world):
    world.acct.buy("BTC/USD", "0.00010")                    # net 0.00009975, under BTC's 0.0001
    code, out = world.run()
    assert code == 0 and out["outcome"] == "nothing_to_do" and out["dust"] == {"BTC/USD": "0.00009975"}
    assert world.acct.submitted == []


def test_the_sell_is_floored_to_the_coins_increment_and_the_remainder_is_dust(world):
    world.acct.buy("ETH/USD", "0.12345678", avg="3000")      # net 0.123165...; ETH grid 0.0001, minimum 0.001
    code, out = world.run()
    held = net_of("0.12345678")
    assert code == 0 and out["outcome"] == "flattened"
    sold = Decimal(out["sold"][0]["qty"])
    assert sold == (held // Decimal("0.0001")) * Decimal("0.0001") and sold == Decimal("0.1231")
    assert world.acct.submitted[0]["qty"] == "0.1231"
    assert Decimal(out["dust"]["ETH/USD"]) == held - sold and out["left"]["positions"] == {}


def test_fractional_quantities_are_sold_exactly(world):
    world.acct.buy("SOL/USD", "37.123456789", avg="150")
    code, out = world.run()
    assert code == 0 and world.acct.submitted[0]["qty"] == "37.03"
    assert out["sold"] == [{"symbol": "SOL/USD", "qty": "37.03", "client_order_id": out["sold"][0]["client_order_id"]}]


def test_without_the_coin_list_it_floors_to_nine_places_and_says_so(world):
    world.coins_boom = RuntimeError("down")
    world.acct.buy("BTC/USD", "0.0123456789")
    code, out = world.run()
    assert code == 0 and world.acct.submitted[0]["qty"] == str(net_of("0.0123456789")).rstrip("0")
    assert any("coin list unreadable (RuntimeError)" in w for w in out["warnings"])


def test_two_coins_are_two_sells_with_their_own_ids(world):
    world.acct.buy("BTC/USD", "0.01")
    world.acct.buy("ETH/USD", "2")
    code, out = world.run()
    assert code == 0 and {s["symbol"] for s in world.acct.submitted} == {"BTC/USD", "ETH/USD"}
    assert len({s["client_order_id"] for s in world.acct.submitted}) == 2


# ---- the STOP flag, the ledger -------------------------------------------------------------------------------------

def test_the_stop_flag_does_not_stop_the_flatten(world):
    world.seed_stop()
    world.stop_path.write_text("stop")
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened" and world.acct.submitted[-1]["type"] == "market"


def test_a_tampered_ledger_refuses_before_anything_is_cancelled(world):
    world.seed_stop()
    lines = world.ledger_path.read_bytes().split(b"\n")
    rec = json.loads(lines[0])
    rec["payload"]["client_order_id"] = "cdt-tampered"
    lines[0] = json.dumps(rec).encode()
    world.ledger_path.write_bytes(b"\n".join(lines))
    sent = len(world.acct.submitted)
    code, out = world.run()
    assert code == 1 and out["outcome"] == "failed" and out["codes"] == ["ledger_unreadable"]
    assert world.acct.cancelled == [] and len(world.acct.submitted) == sent and out["sent"] is False


def test_a_missing_ledger_is_a_fresh_pot_and_the_flatten_still_works(world):
    world.acct.buy("BTC/USD", "0.01")
    assert not world.ledger_path.exists()
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened" and world.of("flatten_run")


# ---- the stock pot and the daily track are never touched ----------------------------------------------------------

def test_dt_orders_and_positions_and_the_daily_tracks_coin_are_untouched(world):
    world.seed_stop()
    dt_open = world.acct.foreign("AAA", "dt-2026-12-11-1-x", "buy", 5)
    dt_pos = world.acct.foreign("BBB", "dt-2026-12-11-2-y", "buy", 9, "filled", 9, "10")
    dt_crypto = world.acct.foreign("BTC/USD", "dt-2026-12-11-3-z", "buy", 1, "filled", 1, "50000")
    daily = world.acct.foreign("BTC/USD", "daily-abc", "buy", 2, "new")
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened"
    assert set(world.acct.cancelled).isdisjoint({dt_open.id, dt_pos.id, dt_crypto.id, daily.id})
    assert all(s["client_order_id"].startswith("cdt-") for s in world.acct.submitted)
    assert [s["qty"] for s in world.acct.submitted if s["type"] == "market"] == ["0.009975"]
    assert dt_open.status.value == "new" and daily.status.value == "new"


def test_the_look_after_midnight_ignores_dt_things_too(world):
    world.acct.foreign("AAA", "dt-2026-12-11-1-x", "buy", 5)
    world.acct.foreign("BTC/USD", "dt-2026-12-11-3-z", "buy", 1, "filled", 1, "50000")
    world.now = at(0, 30, day=12)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flat"


def test_an_order_whose_id_lacks_the_prefix_is_never_cancelled_even_if_the_broker_lists_it(world):
    class Liar:
        def __init__(self):
            self.cancelled = []

        def open_orders_by_prefix(self, prefix, since=None, now=None):
            return [{"order_id": "x1", "client_order_id": "daily-1", "symbol": "BTC/USD", "side": "buy",
                     "type": "stop_limit", "qty": 1.0, "status": "new"}]

        def crypto_positions_by_prefix(self, prefix, fee_taker_bps=0, since=None, now=None):
            return {}

        def cancel_order_by_id(self, oid, prefix=None):
            self.cancelled.append(oid)

        def refresh_pending(self, *a, **k):
            return None

        def submit_crypto_market_sell(self, *a, **k):
            raise AssertionError("must not sell")
    liar = Liar()
    world.deps.make_broker = lambda *a: liar
    code, out = world.run()
    assert liar.cancelled == [] and out["cancel_failed"][0]["reasons"] == ["not a cdt- order"] and code == 1


# ---- failures, dry, usage -------------------------------------------------------------------------------------------

def test_a_sell_the_broker_refuses_is_left_open_and_exit_1(world):
    world.acct.buy("BTC/USD", "0.01")
    world.acct.sell_mode = "raise"
    code, out = world.run()
    assert code == 1 and out["outcome"] == "left_open"
    assert out["left"]["positions"] == {"BTC/USD": "0.009975"}
    assert out["sold"][0]["status"] == "submit outcome unknown"      # the adapter cannot tell a refusal from a loss


def test_a_sell_that_is_still_pending_is_followed_with_bounded_polls(world):
    world.acct.buy("BTC/USD", "0.01")
    world.acct.sell_mode = "pending"
    code, out = world.run()
    assert code == 0 or code == 1
    assert len(world.sleeps) <= fl.SETTLE_TRIES
    assert out["outcome"] in ("flattened", "left_open")


def test_a_pending_sell_that_fills_later_reaches_the_ledger(world):
    world.acct.buy("BTC/USD", "0.01")
    world.acct.sell_mode = "pending"
    real = world.acct.get_order_by_client_id

    def get(coid):
        o = real(coid)
        if coid.startswith("cdt-2026-12-11-f-"):
            o.status, o.filled_qty, o.filled_avg_price = NS(value="filled"), o.qty, "100"
        return o
    world.acct.get_order_by_client_id = get
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened" and len(world.of("fill")) == 1


def test_an_unreadable_account_cancels_nothing(world):
    world.acct.buy("BTC/USD", "0.01")
    world.acct.list_boom = RuntimeError("secret-bearing message")
    code, out = world.run()
    assert code == 1 and out["codes"] == ["read_failed"] and "secret" not in json.dumps(out)
    assert world.acct.cancelled == [] and world.acct.submitted == []


def test_a_broker_that_cannot_be_built_is_exit_1_and_nothing_sent(world):
    def boom(*a):
        raise RuntimeError("no keys")
    world.deps.make_broker = boom
    code, out = world.run()
    assert code == 1 and out["codes"] == ["broker_unavailable"]


def test_dry_reads_and_prints_but_sends_and_writes_nothing_and_ignores_the_window(world):
    world.seed_stop()
    world.acct.buy("ETH/USD", "1")
    world.now = at(15, 0)
    n, sent = len(world.records()), len(world.acct.submitted)
    code, out = world.run("--dry")
    assert code == 0 and out["outcome"] == "dry_run" and out["dry"] is True and "time_gate_ignored" in out
    assert len(out["would_cancel"]) == 1 and {s["symbol"] for s in out["would_sell"]} == {"BTC/USD", "ETH/USD"}
    assert out["would_refuse"] == []
    assert world.acct.cancelled == [] and len(world.acct.submitted) == sent and len(world.records()) == n


def test_usage_error_is_exit_2(world):
    buf = io.StringIO()
    assert fl.main(["--now", "2026-12-11T23:55:00Z"], out=buf, deps=world.deps) == 2
    assert "usage" in json.loads(buf.getvalue())["error"]
    assert fl.main(["--bogus"], out=io.StringIO(), deps=world.deps) == 2


def test_the_script_imports_nothing_from_the_stock_pot_and_has_no_other_account_or_clock_option():
    src = (ROOT / "scripts" / "crypto_flatten.py").read_text(encoding="utf-8")
    assert not [ln for ln in src.splitlines() if ln.startswith(("from engine.daytrade", "import engine.daytrade"))]
    assert "paper=True" in src and "cancel_stale" not in src.replace("never calls\ncancel_stale", "").split('"""')[2]
    for opt in ("--now", "--live", "--endpoint", "--key", "--account"):
        assert f'add_argument("{opt}"' not in src


# ---- chunk 37.22: the flatten's sell is capped at what the account holds ----------------------------------------------

def test_the_flatten_sends_the_account_figure_and_reports_the_cap_on_its_row(world):
    world.acct.buy("BTC/USD", "0.01")
    world.acct.available_override["BTC/USD"] = Decimal("0.009969")
    code, out = world.run()
    net = net_of("0.01")
    sell = [f for f in world.acct.submitted if f["type"] == "market"][0]
    assert sell["qty"] == "0.009969"
    assert out["sold"][0]["qty"] == "0.009969"
    assert out["sold"][0]["qty_capped_by_account"] == {"account": "0.009969", "computed": _s_plain(net)}


def _s_plain(q):
    return fl._s(q // Decimal("0.000001") * Decimal("0.000001"))


def test_the_flatten_is_unchanged_when_the_account_holds_enough(world):
    world.acct.buy("BTC/USD", "0.01")
    code, out = world.run()
    assert code == 0 and "qty_capped_by_account" not in json.dumps(out)


def test_the_flatten_is_unchanged_when_the_position_list_cannot_be_read(world):
    world.acct.buy("BTC/USD", "0.01")
    world.acct.positions_boom = RuntimeError("secret-bearing text")
    code, out = world.run()
    assert out["sold"][0]["qty"] == _s_plain(net_of("0.01")) and "qty_capped_by_account" not in json.dumps(out)
    assert "secret" not in json.dumps(out)


def test_the_flatten_failed_row_carries_the_cap_too(world):
    world.acct.buy("BTC/USD", "0.01")
    world.acct.available_override["BTC/USD"] = Decimal("0.009969")
    world.acct.sell_mode = "raise"
    code, out = world.run()
    row = (out["sell_failed"] or out["sold"])[0]
    assert row["qty"] == "0.009969" and row["qty_capped_by_account"]["account"] == "0.009969", out


def test_the_flatten_sells_nothing_of_a_coin_listed_with_nothing_available(world):
    world.acct.buy("BTC/USD", "0.01")
    world.acct.available_override["BTC/USD"] = Decimal("0")
    code, out = world.run()
    assert [f for f in world.acct.submitted if f["type"] == "market"] == []
    assert out["sell_failed"][0]["qty_capped_by_account"] == {"account": "0", "computed": _s_plain(net_of("0.01"))}


def test_the_flatten_sells_a_coin_the_position_list_does_not_name_as_today(world):
    world.acct.buy("BTC/USD", "0.01")
    world.acct.get_all_positions = lambda: [NS(symbol="AAPL", asset_class=NS(value="us_equity"), qty="10",
                                               qty_available="10")]
    code, out = world.run()
    sell = [f for f in world.acct.submitted if f["type"] == "market"][0]
    assert sell["qty"] == _s_plain(net_of("0.01")) and "qty_capped_by_account" not in out["sold"][0]


# ---- chunk 37.21: the flatten is the last line, it sends whatever the broker has been refusing ---------------------

def _seed_refusals(world, n=3, symbol="BTC/USD"):
    led = ledger_mod.Ledger(world.ledger_path)
    for i in range(n):
        coid = f"cdt-2026-12-11-sell-{i}"
        led.append("order", {"order": {"symbol": symbol, "side": "sell", "order_type": "market"},
                             "client_order_id": coid, "broker": CFG.broker})
        led.append("note", {"msg": aa.UNKNOWN, "error": "APIError", "http_status": 403, "broker_code": 40310000,
                            "request_id": None, "broker_message": None, "client_order_id": coid,
                            "broker": CFG.broker})


def test_the_flatten_still_sends_its_sell_while_the_broker_is_refusing_and_reports_it(world):
    world.acct.buy("BTC/USD", "0.01")
    world.acct.buy("ETH/USD", "0.1")
    _seed_refusals(world)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened"
    assert sorted(s["symbol"] for s in out["sold"]) == ["BTC/USD", "ETH/USD"]
    assert len([f for f in world.acct.submitted if f["side"] == "sell"]) == 2
    b = out["broker_refusing"]
    assert b["http_status"] == 403 and b["broker_code"] == 40310000 and b["count"] == 3 and b["next_try"]


def test_the_flatten_reports_no_block_when_the_broker_is_not_refusing(world):
    world.acct.buy("BTC/USD", "0.01")
    _seed_refusals(world, n=2)
    code, out = world.run()
    assert out["outcome"] == "flattened" and "broker_refusing" not in out


# ---- chunk 37.23: a probe left resting is cancelled and reported as a probe ---------------------------------------------

PROBE_COID = "cdt-probe-2026-12-11-ab12cd34"


def _rest_probe(world, in_ledger=True, coid=PROBE_COID):
    """A probe limit buy Alpaca took and nobody cancelled; the ledger has its order and `probe_accepted`."""
    o = _order(coid, "p-1", "BTC/USD", "buy", "0.0004", "new", 0, None, typ="limit", limit="24997.5")
    world.acct.orders.append(o)
    if in_ledger:
        led = ledger_mod.Ledger(world.ledger_path)
        led.append("order", {"order": {"symbol": "BTC/USD", "side": "buy", "order_type": "limit"},
                             "client_order_id": coid, "probe": True, "broker": CFG.broker})
        led.append("note", {"msg": "order submitted, not yet filled", "order_id": "p-1", "status": "new",
                            "client_order_id": coid, "broker": CFG.broker})
        led.append("note", {"msg": "probe_accepted", "order_id": "p-1", "client_order_id": coid,
                            "symbol": "BTC/USD", "broker": CFG.broker})
    return o


def test_the_flatten_cancels_a_resting_probe_and_reports_it_as_a_probe(world):
    _rest_probe(world)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened" and world.acct.cancelled == ["p-1"]
    assert out["probes_cancelled"] == [{"order_id": "p-1", "client_order_id": PROBE_COID, "symbol": "BTC/USD"}]
    assert out["cancelled"] == ["p-1"] and out["sold"] == [] and out["left"]["orders"] == []
    msgs = [r["payload"]["msg"] for r in world.records() if r["kind"] == "note"]
    assert "probe_cancelled" in msgs
    from engine.cryptotrade import refusing
    assert refusing.open_probes(world.records(), CFG.broker) == []
    run = world.of("flatten_run")[0]
    assert run["probes_cancelled"] == out["probes_cancelled"]


def test_the_flatten_cancels_a_probe_the_ledger_does_not_know_by_its_id_at_the_broker(world):
    _rest_probe(world, in_ledger=False)
    code, out = world.run()
    assert code == 0 and world.acct.cancelled == ["p-1"] and len(out["probes_cancelled"]) == 1
    assert [p for p in world.of("flatten_run")[0]["cancelled"]] == ["p-1"]


def test_a_probe_that_does_not_cancel_is_left_loudly_and_not_listed_as_cancelled(world):
    _rest_probe(world)
    world.acct.never_cancels.add("p-1")
    code, out = world.run()
    assert code == 1 and out["outcome"] == "left_open" and out["probes_cancelled"] == []
    assert out["left"]["orders"][0]["probe"] is True and out["cancel_failed"]


def test_dry_run_marks_the_probe_and_cancels_nothing(world):
    _rest_probe(world)
    code, out = world.run("--dry")
    assert code == 0 and out["would_cancel"][0]["probe"] is True and world.acct.cancelled == []


def test_an_ordinary_order_is_not_marked_a_probe(world):
    world.seed_stop()
    code, out = world.run("--dry")
    assert "probe" not in out["would_cancel"][0]
    code, out = world.run()
    assert out["probes_cancelled"] == []


# ---- 42.7 (A7): a flatten's order record carries why, with the flat-from time of the config ---------------------------
import uuid as _uuid  # noqa: E402

sys.path.insert(0, str(ROOT / "tests"))
from ledger_fields import drop_added_fields  # noqa: E402


def _sells(world):
    return [r["payload"] for r in world.records()
            if r["kind"] == "order" and r["payload"]["client_order_id"].startswith("cdt-2026-12-11-f-")]


def test_42_7_the_flatten_sell_carries_why(world):
    world.seed_stop()
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened"
    (rec,) = _sells(world)
    assert rec["why"] == {"kind": "flatten", "rule": f"flat_from {CFG.flat_from:%H:%M} UTC: sell every cdt- coin",
                          "at": "2026-12-11T23:55:00Z", "stop_price": None, "parent_client_order_id": None,
                          "source": "crypto_flatten"}
    assert "23:55" in rec["why"]["rule"]


def test_42_7_the_flat_from_time_in_why_is_read_from_the_config(world):
    # not a literal in the script: the rule text is built from cfg.flat_from, whatever the file says
    assert fl._flatten_why(at(23, 41), NS(flat_from=datetime(2026, 1, 1, 23, 41).time()))["rule"].startswith(
        "flat_from 23:41 UTC")
    world.seed_stop()
    code, out = world.run()
    assert code == 0 and out["flat_from"] in _sells(world)[0]["why"]["rule"]


def test_42_7_without_why_the_request_and_the_records_are_the_same(tmp_path, monkeypatch):
    monkeypatch.setattr(fl, "uuid", NS(uuid4=lambda: _uuid.UUID(int=7)))
    runs = []
    for name, strip in (("with", False), ("without", True)):
        (tmp_path / name).mkdir()
        w = World(tmp_path / name)
        w.seed_stop()
        if strip:
            monkeypatch.setattr(fl, "_flatten_why", lambda *a: None)
        assert w.run()[0] == 0
        runs.append((w.acct.submitted, w.records()))
    (sent_a, recs_a), (sent_b, recs_b) = runs
    assert sent_a == sent_b and [r["kind"] for r in recs_a] == [r["kind"] for r in recs_b]
    assert any("why" in r["payload"] for r in recs_a) and not any("why" in r["payload"] for r in recs_b)
    strip_ts = lambda rs: [{k: v for k, v in r.items() if k not in ("ts_utc", "hash", "prev_hash")} for r in rs]  # noqa: E731
    assert strip_ts(drop_added_fields(recs_a)) == strip_ts(recs_b)
