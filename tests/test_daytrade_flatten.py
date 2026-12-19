"""Spec 35, chunk 35.7 (A10, A11): a job flattens the pot before the close without the session.

Fake clients only: no network, no keys, nothing is ever sent to Alpaca. The real adapter runs on a stateful fake
account (orders, legs, positions) and writes a real ledger; the clock, the market clock and the sleep are injected.
"""
import ast
import json
import re
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import alpaca_adapter as aa  # noqa: E402
from engine import governor, ledger as ledger_mod  # noqa: E402
from engine.daytrade import config as dtconfig  # noqa: E402
from engine.daytrade import pot  # noqa: E402
import daytrade_flatten as fl  # noqa: E402

UTC = timezone.utc
CFG = dtconfig.load()
ENV = {"APCA_API_KEY_ID": "dummy-id-for-tests", "APCA_API_SECRET_KEY": "dummy-secret-for-tests"}
DAY = (2026, 12, 10)                                 # a Thursday; New York winter time, UTC-5
WORKFLOW = ROOT / ".github" / "workflows" / "daytrade-flatten.yml"


class Clock:
    def __init__(self):
        self.t = datetime(*DAY, 20, 50, tzinfo=UTC)       # 15:50 New York

    def at(self, hh, mm=0, day=DAY):
        """Set the clock to a New York wall-clock time (winter: UTC-5)."""
        self.t = datetime(*day, hh + 5, mm, tzinfo=UTC)


@pytest.fixture
def clock(monkeypatch):
    c = Clock()

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return c.t if tz else c.t.replace(tzinfo=None)

    monkeypatch.setattr(ledger_mod, "datetime", Frozen)
    return c


# ---- a stateful fake Alpaca account --------------------------------------------------------------------------------

def _order(coid, oid, symbol, side, qty, status="new", filled=0, avg=None, typ="market", legs=None, group=None,
           role=None, stop=None, limit=None):
    return NS(id=oid, client_order_id=coid, status=NS(value=status), side=NS(value=side), qty=str(qty),
              filled_qty=str(filled), filled_avg_price=None if avg is None else str(avg), symbol=symbol,
              legs=legs, group_id=group, group_role=role, type=typ, stop_price=stop, limit_price=limit,
              order_class="simple", asset_class="us_equity")


class Account:
    """Stands in for alpaca's TradingClient and holds the account's state: what is open, what is held. A leg holds
    its shares: a sell that is not covered by the shares no open leg holds raises, as Alpaca refuses it."""

    def __init__(self):
        self.orders = []              # top-level orders (their legs nested)
        self.positions = {}           # the account's position per symbol (every track's)
        self.submitted, self.cancelled, self.requests = [], [], []
        self.cancel_polls = 0         # a cancel stays pending_cancel for this many get_orders(filter) reads
        self.cancel_boom = None
        self.leg_race = False         # a bracket's legs are one-cancels-other: cancelling one closes its sibling
        self._taken = set()
        self.list_boom = None
        self.sell_mode = "fill"       # fill | pending | raise
        self.sell_price = 21.0
        self._n = 0
        self._pending = {}
        self.elapsed = 0.0
        self.drip = []                # [(seconds after the sell, cumulative filled)]: sell_mode "drip"
        self._dripping = []           # [(order, symbol, qty_total)]

    # -- seeding
    def daily_order(self, symbol="SPY", qty=3, coid=None):
        o = _order(coid or str(uuid.uuid4()), f"d-{len(self.orders)}", symbol, "buy", qty, typ="limit")
        self.orders.append(o)
        return o

    def bracket(self, symbol="AAA", qty=20, avg=20.0, n=1, filled=True, stop=19.5, target=21.0):
        """An open dt- bracket: the entry filled (or still open) and its two legs open."""
        coid = f"dt-2026-12-10-{n}-{uuid.uuid4()}"
        oid = f"p-{symbol}-{n}"
        legs = [_order(f"leg-s-{oid}", f"s-{oid}", symbol, "sell", qty, status="held", typ="stop", group=oid,
                       role="stop_loss", stop=stop),
                _order(f"leg-t-{oid}", f"t-{oid}", symbol, "sell", qty, status="new", typ="limit", group=oid,
                       role="take_profit", limit=target)]
        o = _order(coid, oid, symbol, "buy", qty, status="filled" if filled else "new",
                   filled=qty if filled else 0, avg=avg if filled else None, legs=legs, group=oid)
        self.orders.append(o)
        if filled:
            self.positions[symbol] = self.positions.get(symbol, 0) + qty
        return o

    def held_by_legs(self, symbol):
        return sum(float(leg.qty) for o in self.orders for leg in (o.legs or [])
                   if leg.symbol == symbol and str(leg.status.value) not in aa.FINAL_STATUSES)

    # -- the client interface the adapter uses
    def get_account(self):
        return NS(equity="2000", cash="2000", last_equity="2000")

    def get_all_positions(self):
        return [NS(symbol=s, qty=str(q), asset_class="us_equity", current_price="20") for s, q in self.positions.items()
                if q]

    def _tick(self):
        if self.cancel_polls:
            self.cancel_polls -= 1
            if not self.cancel_polls:
                for o in self._pending.values():
                    o.status = NS(value="canceled")
                self._pending = {}

    def advance(self, seconds):
        """Time passes at the broker: a dripping sell fills as scheduled (partially, then in full)."""
        self.elapsed += seconds
        for o, sym, qty in self._dripping:
            done = max([c for t, c in self.drip if t <= self.elapsed], default=0)
            have = float(o.filled_qty)
            if done > have:
                self.positions[sym] -= done - have
                o.filled_qty = str(done)
                o.filled_avg_price = str(self.sell_price)
                o.status = NS(value="filled" if done >= qty else "partially_filled")

    def _open(self, o):
        return str(o.status.value) not in aa.FINAL_STATUSES

    def get_orders(self, filter=None):
        if self.list_boom:
            raise self.list_boom
        if filter is not None:
            self._tick()
            return list(self.orders)
        out = []
        for o in self.orders:
            if self._open(o):
                out.append(o)
            out += [x for x in (o.legs or []) if self._open(x)]
        return out

    def _find(self, oid):
        for o in self.orders:
            if o.id == oid:
                return o, None
            for leg in o.legs or []:
                if leg.id == oid:
                    return leg, o
        return None, None

    def cancel_order_by_id(self, oid):
        if self.cancel_boom:
            raise self.cancel_boom
        self.cancelled.append(oid)
        o, parent = self._find(oid)
        if self.leg_race and parent is not None:             # an OCO pair: the first leg's cancel takes the other,
            if oid in self._taken:                                # which the listings still show open for a moment
                o.status = NS(value="canceled")
                raise RuntimeError("order is not cancelable")     # Alpaca's APIError for a closed order
            self._taken.update(leg.id for leg in parent.legs if leg.id != oid)
        targets = [o] + list(o.legs or [])
        for t in targets:
            if self._open(t):
                if self.cancel_polls:
                    t.status = NS(value="pending_cancel")
                    self._pending[t.id] = t
                else:
                    t.status = NS(value="canceled")

    def get_order_by_id(self, oid):
        o, _parent = self._find(oid)
        if o is None:
            raise KeyError(oid)
        return o

    def get_order_by_client_id(self, coid):
        for o in self.orders:
            if o.client_order_id == coid:
                return o
        raise KeyError(coid)

    def submit_order(self, order_data):
        _tag, f = order_data
        self.submitted.append(f)
        sym, qty = f["symbol"], f["qty"]
        free = self.positions.get(sym, 0) - self.held_by_legs(sym)
        if self.sell_mode == "raise" or qty > free + 1e-9:
            raise RuntimeError("insufficient qty available")
        self._n += 1
        if self.sell_mode == "drip":
            o = _order(f["client_order_id"], f"x-{self._n}", sym, "sell", qty, status="accepted")
            self._dripping.append((o, sym, qty))
        elif self.sell_mode == "pending":
            o = _order(f["client_order_id"], f"x-{self._n}", sym, "sell", qty, status="accepted")
        else:
            o = _order(f["client_order_id"], f"x-{self._n}", sym, "sell", qty, status="filled", filled=qty,
                       avg=self.sell_price)
            self.positions[sym] -= qty
        self.orders.append(o)
        return o


def open_clock(close="16:00", day="2026-12-10"):
    return {"is_open": True, "market_day": True, "date": day, "open": "09:30", "close": close,
            "early_close": close != "16:00", "now_ny": "x"}


class World:
    def __init__(self, tmp_path, clock):
        self.tmp, self.clock = tmp_path, clock
        self.ledger_path = tmp_path / "dt-ledger.jsonl"
        self.acct = Account()
        self.clock_answer = open_clock()
        self.built = 0
        self.sleeps = []
        self.broker_boom = None
        self.stop_path = tmp_path / "NOSTOP"
        self.deps = fl.Deps(now=lambda: self.clock.t, clock=self._clock, make_broker=self._broker,
                            sleep=self._sleep, stop_path=self.stop_path)

    def _sleep(self, seconds):
        """A fake sleep: nothing waits; the clock and the broker's account move on by the seconds asked."""
        self.sleeps.append(seconds)
        self.clock.t += timedelta(seconds=seconds)
        self.acct.advance(seconds)

    def _clock(self):
        if isinstance(self.clock_answer, Exception):
            raise self.clock_answer
        return self.clock_answer

    def _broker(self, ledger, limits, cfg, stop_path):
        self.built += 1
        if self.broker_boom:
            raise self.broker_boom
        br = aa.AlpacaPaperBroker(ledger, limits, cfg.pot_usd, paper=True, client=self.acct, env=ENV,
                                  stop_path=stop_path, broker_name=cfg.broker,
                                  request_builder=lambda o, c: ("SELL", aa.request_fields(o, c)))
        br._filter_builder = lambda **k: NS(**k)
        br._nested_builder = lambda: None
        return br

    def seed_ledger(self, o, qty=None, avg=20.0, filled=True):
        """The ledger records the real adapter writes for a filled bracket entry (what the session left behind)."""
        led = ledger_mod.Ledger(self.ledger_path)
        qty = qty or int(float(o.qty))
        led.append("order", {"order": {"symbol": o.symbol, "side": "buy", "qty": qty, "est_price": avg,
                                       "order_type": "market", "asset_class": "us_equity"},
                             "broker": CFG.broker, "client_order_id": o.client_order_id, "sent_as": "bracket",
                             "stop_price": 19.5, "target_price": 21.0})
        if filled:
            led.append("fill", {"symbol": o.symbol, "side": "buy", "qty": float(qty), "price": avg,
                                "order_id": o.id, "client_order_id": o.client_order_id, "status": "filled",
                                "broker": CFG.broker})

    def run(self, *args):
        import io
        buf = io.StringIO()
        code = fl.main(list(args) + ["--ledger", str(self.ledger_path)], env=ENV, out=buf, deps=self.deps)
        return code, json.loads(buf.getvalue())

    def records(self):
        return list(ledger_mod.Ledger(self.ledger_path))


@pytest.fixture
def world(tmp_path, clock):
    return World(tmp_path, clock)


def two_tracks(world):
    """A dt- bracket (AAA, 20 shares) and, beside it, the daily track's order and shares in the same account."""
    o = world.acct.bracket("AAA", 20)
    world.seed_ledger(o)
    world.acct.positions["SPY"] = 7                  # the daily track's shares
    world.acct.daily_order("SPY", 3)                 # the daily track's open order
    return o


# ---- A10: cancels every open dt- order and sells every dt- position ------------------------------------------------

def test_a_bracket_is_cancelled_and_its_shares_are_sold(world):
    o = two_tracks(world)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened" and out["sent"] is True
    assert set(world.acct.cancelled) == {leg.id for leg in o.legs}      # the entry filled: its two legs are open
    assert len(world.acct.submitted) == 1
    sent = world.acct.submitted[0]
    assert (sent["symbol"], sent["side"], sent["qty"]) == ("AAA", "sell", 20)
    assert re.fullmatch(r"dt-2026-12-10-f-1-[0-9a-f-]{36}", sent["client_order_id"])
    assert out["left"] == {"orders": [], "order_ids": [], "positions": {}}


def test_the_cancels_land_before_the_sell_is_sent(world):
    """The open legs hold the shares: the fake account refuses a sell while they are open (as Alpaca does)."""
    two_tracks(world)
    world.acct.cancel_polls = 12                                 # the cancels take twelve looks to land
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened"
    assert len(world.sleeps) >= 1 and all(s == fl.SETTLE_SECONDS for s in world.sleeps)
    assert len(world.acct.submitted) == 1


def test_every_open_dt_order_is_cancelled_a_standalone_one_and_a_bracket_that_never_filled(world):
    world.acct.bracket("AAA", 10, n=1, filled=False)             # entry still open, legs held
    plain = _order("dt-2026-12-10-2-zzz", "plain-1", "BBB", "buy", 5, typ="limit")
    world.acct.orders.append(plain)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened"
    assert "plain-1" in world.acct.cancelled and "p-AAA-1" in world.acct.cancelled
    assert world.acct.submitted == []                            # nothing was held, nothing to sell
    assert all(not world.acct._open(o) for o in world.acct.orders)


def test_every_dt_position_is_sold_one_sell_each_with_its_own_id(world):
    for n, (sym, q) in enumerate([("AAA", 20), ("BBB", 12)], start=1):
        world.seed_ledger(world.acct.bracket(sym, q, n=n))
    code, out = world.run()
    assert code == 0
    sold = {(s["symbol"], s["side"], s["qty"]) for s in world.acct.submitted}
    assert sold == {("AAA", "sell", 20), ("BBB", "sell", 12)}
    assert len({s["client_order_id"] for s in world.acct.submitted}) == 2
    assert world.acct.positions == {"AAA": 0, "BBB": 0}


def test_only_the_dt_part_of_a_symbol_the_daily_track_also_holds_is_sold(world):
    world.seed_ledger(world.acct.bracket("AAA", 20))
    world.acct.positions["AAA"] += 5                             # the daily track holds 5 more of the same symbol
    code, _out = world.run()
    assert code == 0 and world.acct.submitted[0]["qty"] == 20
    assert world.acct.positions["AAA"] == 5


# ---- A10: touches nothing else --------------------------------------------------------------------------------------

def test_the_daily_tracks_orders_and_shares_are_untouched(world):
    two_tracks(world)
    daily = [o for o in world.acct.orders if not o.client_order_id.startswith("dt-")]
    code, _out = world.run()
    assert code == 0
    assert [o.id for o in daily] and not set(world.acct.cancelled) & {o.id for o in daily}
    assert all(s["symbol"] == "AAA" for s in world.acct.submitted)
    assert world.acct.positions["SPY"] == 7
    assert all(str(o.status.value) == "new" for o in daily)


def test_an_order_without_the_prefix_is_never_cancelled_even_if_a_broker_lists_it(world):
    class Liar:
        """A broker that wrongly lists a foreign order and a foreign leg as the pot's."""
        def __init__(self):
            self.cancelled = []

        def open_orders_by_prefix(self, prefix, since=None, now=None):
            base = {"symbol": "SPY", "side": "sell", "qty": 1.0, "filled_qty": 0.0, "status": "new", "type": "limit",
                    "role": None, "stop_price": None, "limit_price": None}
            return [{**base, "order_id": "f-1", "client_order_id": "daily-1", "parent_client_order_id": "daily-1",
                     "is_leg": False},
                    {**base, "order_id": "f-2", "client_order_id": "leg-x", "parent_client_order_id": "daily-1",
                     "is_leg": True}]

        def positions_by_prefix(self, prefix, since=None, now=None):
            return {}

        def cancel_by_id(self, *a, **k):
            self.cancelled.append(a)
            raise AssertionError("must not be called")

        def refresh_pending(self, *a, **k):
            return NS(updated=[], still_open=[], stale=[], errors=[])
    liar = Liar()
    world.deps.make_broker = lambda *a: liar
    code, out = world.run()
    assert code == 1 and liar.cancelled == [] and out["skipped_foreign"] == ["f-1", "f-2"]
    assert out["outcome"] == "left_open"


def test_the_prefix_the_script_uses_is_the_configs(world):
    seen = []

    class Spy:
        def open_orders_by_prefix(self, prefix, since=None, now=None):
            seen.append(prefix)
            return []

        def positions_by_prefix(self, prefix, since=None, now=None):
            seen.append(prefix)
            return {}
    world.deps.make_broker = lambda *a: Spy()
    assert world.run()[0] == 0 and set(seen) == {"dt-"}


# ---- A10: writes the ledger ----------------------------------------------------------------------------------------

def test_the_results_are_written_to_the_ledger_and_the_pot_reads_them(world):
    two_tracks(world)
    code, out = world.run()
    assert code == 0 and out["record_written"] is True
    recs = world.records()
    kinds = [(r["kind"], r["payload"].get("msg")) for r in recs]
    assert ("note", "cancel_requested") in kinds and ("note", "cancel_result") in kinds
    sells = [r for r in recs if r["kind"] == "fill" and r["payload"]["side"] == "sell"]
    assert len(sells) == 1 and sells[0]["payload"]["qty"] == 20 and sells[0]["payload"]["price"] == 21.0
    assert sells[0]["payload"]["broker"] == "alpaca_paper_dt"
    run_note = [r for r in recs if r["payload"].get("msg") == "flatten_run"]
    assert len(run_note) == 1 and run_note[0]["payload"]["outcome"] == "flattened"
    assert run_note[0]["payload"]["sold"][0]["symbol"] == "AAA"
    assert ledger_mod.Ledger(world.ledger_path).verify() == (True, None)
    state = pot.from_ledger(str(world.ledger_path), CFG, world.clock.t)
    assert state.ok and not state.positions and state.closed_trades[-1]["leg"] == "flatten"
    assert round(state.realized_total, 2) == 20.0                # 20 shares bought at 20.00, sold at 21.00


def test_a_sell_that_has_not_filled_yet_is_recorded_and_left_open_so_the_run_fails(world):
    two_tracks(world)
    world.acct.sell_mode = "pending"
    code, out = world.run()
    assert code == 1 and out["outcome"] == "left_open" and "left_open" in out["codes"]
    assert out["left"]["orders"] == ["x-1"] and out["left"]["positions"] == {"AAA": 20.0}
    assert any(r["payload"].get("msg") == "flatten_run" for r in world.records())


def test_a_sell_that_fills_in_two_parts_over_50_seconds_is_followed_and_the_run_is_flat_in_one_run(world):
    """A?dt-flatten-waits, the record of 2026-12-11: a sell of 3 filled 1, then 2, 50 seconds later."""
    o = world.acct.bracket("DAL", 3)
    world.seed_ledger(o)
    world.acct.sell_mode = "drip"
    world.acct.drip = [(20, 1), (50, 3)]
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened" and out["left"] == {"orders": [], "order_ids": [], "positions": {}}
    assert sum(world.sleeps) >= 50
    fills = [r["payload"] for r in world.records() if r["kind"] == "fill" and r["payload"]["side"] == "sell"]
    assert [f["qty"] for f in fills] == [1.0, 2.0]
    assert not [r for r in world.records() if r["payload"].get("msg") == "flatten_alert"]


def _reads_fail_after_the_sell(world, fails):
    """After a sell is sent the account's order listing raises for the next `fails` reads (None: every read)."""
    n = {"i": 0}
    orig = world.acct.get_orders

    def get_orders(filter=None):
        if world.acct.submitted:
            n["i"] += 1
            if fails is None or n["i"] <= fails:
                raise RuntimeError("boom")
        return orig(filter)
    world.acct.get_orders = get_orders


def test_one_failed_read_in_the_follow_is_counted_and_the_sells_are_still_followed(world):
    """31.9: a transient read error must not abort the follow; the run still ends on a successful read."""
    o = world.acct.bracket("DAL", 3)
    world.seed_ledger(o)
    world.acct.sell_mode = "drip"
    world.acct.drip = [(20, 1), (50, 3)]
    _reads_fail_after_the_sell(world, 1)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened" and out["follow_read_errors"] >= 1, out["outcome"]
    assert out["left"] == {"orders": [], "order_ids": [], "positions": {}}
    assert sum(world.sleeps) >= 50


def test_a_follow_that_never_reads_says_failed_with_its_own_code_never_flat(world, clock):
    two_tracks(world)
    world.acct.sell_mode = "pending"
    _reads_fail_after_the_sell(world, None)
    code, out = world.run()
    assert code == 1 and out["outcome"] == "failed" and "follow_read_failed" in out["codes"]
    assert out["sent"] is True and out["sold"] and out["follow_read_errors"] >= 2
    assert out["left"] is None and "flattened" not in json.dumps(out["outcome"])
    assert clock.t.astimezone(fl.NY).time() >= dtconfig.REGULAR_CLOSE      # it kept trying until the window ended
    assert len(world.sleeps) < 400                                          # and the loop is bounded
    note = [r["payload"] for r in world.records() if r["payload"].get("msg") == "flatten_run"][-1]
    assert note["outcome"] == "failed"


def test_a_follow_whose_last_reads_fail_judges_by_the_last_successful_read(world):
    two_tracks(world)
    world.acct.sell_mode = "pending"
    n = {"i": 0}
    orig = world.acct.get_orders

    def get_orders(filter=None):
        if world.acct.submitted:
            n["i"] += 1
            if n["i"] >= 3:
                raise RuntimeError("boom")
        return orig(filter)
    world.acct.get_orders = get_orders
    code, out = world.run()
    assert code == 1 and out["outcome"] == "left_open" and out["left"]["orders"]
    assert out["follow_read_errors"] >= 1


def test_the_follow_stops_at_the_close_and_then_it_judges(world, clock):
    """Window's end: a sell that never fills is followed until the close (16:00), not for ever, then left_open."""
    two_tracks(world)
    world.acct.sell_mode = "pending"
    code, out = world.run()
    assert code == 1 and out["outcome"] == "left_open"
    assert clock.t.astimezone(fl.NY).time() >= dtconfig.REGULAR_CLOSE
    assert sum(world.sleeps) >= 9 * 60                       # it did wait out the window from 15:50 to 16:00
    assert len(world.sleeps) < 400                            # and the wait is bounded


def test_a_sell_the_broker_rejects_ends_the_wait_early_and_the_run_fails(world, clock):
    """A final state ends the follow: a rejected sell is not waited on to the close."""
    two_tracks(world)
    world.acct.sell_mode = "raise"
    code, out = world.run()
    assert code == 1 and out["outcome"] == "left_open"
    assert sum(world.sleeps) < 60


def test_a_run_that_exits_non_zero_writes_one_alert_record_and_a_clean_run_writes_none(world):
    two_tracks(world)
    world.acct.sell_mode = "raise"
    code, out = world.run()
    assert code == 1 and out["alert_written"] is True
    alerts_ = [r["payload"] for r in world.records() if r["payload"].get("msg") == "flatten_alert"]
    assert len(alerts_) == 1
    a = alerts_[0]
    assert a["outcome"] == "left_open" and a["codes"] == ["left_open"] and a["source"] == "daytrade_flatten"
    assert a["left_positions"] == 1 and a["left_orders"] == 0


def test_a_run_that_failed_before_acting_also_writes_an_alert_record(world):
    two_tracks(world)
    world.stop_path.write_text("stop")
    code, out = world.run()
    assert code == 1 and out["codes"] == ["stop_flag"]
    alerts_ = [r["payload"] for r in world.records() if r["payload"].get("msg") == "flatten_alert"]
    assert [a["codes"] for a in alerts_] == [["stop_flag"]]


def test_a_clean_dry_or_idle_run_writes_no_alert_record(world):
    code, out = world.run()                                  # nothing to do
    assert code == 0
    code, out = world.run("--dry")
    assert code == 0
    assert not [r for r in world.records() if r["payload"].get("msg") == "flatten_alert"]


def _alert_ledger(world):
    two_tracks(world)
    world.acct.sell_mode = "raise"
    world.run()
    return world.ledger_path


def test_alerts_py_turns_the_alert_record_into_one_issue_with_a_stable_key(world, tmp_path):
    import daytrade_alerts as alerts
    path = _alert_ledger(world)
    recs = alerts.read_records(str(path))
    s = alerts.summarize(recs, experiment="DT-0001")
    title, body, key = alerts.build(s)
    assert "flatten-failed" in title and key in title and "left_open" in body
    s2 = alerts.summarize(recs + [{"seq": 999, "kind": "note", "payload": {
        "msg": "flatten_alert", "outcome": "failed", "codes": ["clock_unreadable"], "left_orders": 0,
        "left_positions": 0}}], experiment="DT-0001")
    assert alerts.build(s2)[2] == key                       # the next day's failure adds a comment, not an issue
    only_flatten = alerts.summarize(recs)
    assert alerts.kinds(only_flatten) == ["flatten-failed"]   # the run's refusals and fills do not add kinds


def test_alerts_py_flatten_mode_alerts_on_a_failed_run_with_no_record(tmp_path):
    import daytrade_alerts as alerts
    s = alerts.summarize([], failed=True)
    title, body, key = alerts.build(s)
    assert alerts.kinds(s) == ["flatten-failed"]
    assert key == alerts.build(alerts.summarize([], failed=True, reasons=["run-cancelled"]))[2]
    assert alerts.build(alerts.summarize([])) is None


# ---- A10: exits non-zero when anything is left ---------------------------------------------------------------------

def test_a_failing_sell_leaves_the_position_and_exits_non_zero(world):
    two_tracks(world)
    world.acct.sell_mode = "raise"
    code, out = world.run()
    assert code == 1 and out["outcome"] == "left_open"
    assert out["left"]["positions"] == {"AAA": 20.0}
    assert out["left"]["orders"] == []                           # the cancels did land
    assert "AAA" in json.dumps(out["sell_failed"]) or out["sent"] is not None


def test_a_cancel_that_fails_leaves_the_order_and_exits_non_zero(world):
    two_tracks(world)
    world.acct.cancel_boom = RuntimeError("secret detail that must not be printed")
    code, out = world.run()
    assert code == 1 and out["outcome"] == "left_open"
    assert out["cancel_failed"] and "secret detail" not in json.dumps(out)
    assert out["left"]["orders"]


def test_a_leg_the_brokers_parent_cancel_already_took_is_already_closed_not_a_failed_cancel(world):
    """A?dt-cancel-sibling, records 26, 30 and 34 of 2026-12-11: the leg's cancel is refused because it is closed."""
    two_tracks(world)
    world.acct.leg_race = True
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened"
    assert out["cancel_failed"] == [] and len(out["already_closed"]) == 1 and len(out["cancelled"]) == 1
    notes = [r["payload"] for r in world.records() if r["payload"].get("msg") == "cancel_result"]
    assert sorted(n["result"] for n in notes) == ["already_closed", "cancel accepted"]
    run = [r["payload"] for r in world.records() if r["payload"].get("msg") == "flatten_run"][-1]
    assert run["cancel_failed"] == [] and len(run["already_closed"]) == 1


def test_a_leg_the_broker_closed_before_the_lookup_is_already_closed_not_a_cancel_failure(world):
    """35.23, ledger record 52 of 2026-12-11: the pre-check finds the partner leg final ("the order is not open")."""
    two_tracks(world)
    orig = world.acct.cancel_order_by_id

    def cancel(oid):
        _o, parent = world.acct._find(oid)
        orig(oid)
        if parent is not None:
            for leg in parent.legs:
                if leg.id != oid and world.acct._open(leg):
                    leg.status = NS(value="canceled")      # the broker closes the OCO partner at once
    world.acct.cancel_order_by_id = cancel
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened"
    assert out["cancel_failed"] == [] and len(out["already_closed"]) == 1 and len(out["cancelled"]) == 1


def test_a_leg_that_is_still_open_after_a_refused_cancel_stays_a_cancel_failure(world):
    two_tracks(world)
    world.acct.cancel_boom = RuntimeError("secret detail")           # refuses, and the legs stay open
    code, out = world.run()
    assert code == 1 and out["cancel_failed"] and out["already_closed"] == []


def test_a_sell_the_adapter_refuses_is_reported_and_exits_non_zero(world):
    two_tracks(world)
    world.deps.stop_path = world.tmp / "NOSTOP"                  # not set: the refusal comes from the governor
    limits_boom = {}

    class RefusingBroker:
        def __init__(self, inner):
            self.inner = inner

        def __getattr__(self, name):
            return getattr(self.inner, name)

        def sell_by_prefix(self, *a, **k):
            limits_boom["called"] = True
            return aa.Rejection("governor", ("refused for the test",))
    real = world._broker
    world.deps.make_broker = lambda *a: RefusingBroker(real(*a))
    code, out = world.run()
    assert limits_boom == {"called": True} and code == 1
    assert out["sell_failed"][0]["reasons"] == ["governor: refused for the test"]
    assert out["left"]["positions"] == {"AAA": 20.0}


def test_orders_that_cannot_be_read_stop_the_run_before_anything_is_cancelled(world):
    two_tracks(world)
    world.acct.list_boom = RuntimeError("boom")
    code, out = world.run()
    assert code == 1 and out["codes"] == ["read_failed"] and out["sent"] is False
    assert world.acct.cancelled == [] and world.acct.submitted == []


def test_a_full_page_of_orders_is_a_failed_read_not_a_partial_flatten(world, monkeypatch):
    two_tracks(world)
    monkeypatch.setattr(aa, "ORDERS_PAGE_MAX", 2)
    code, out = world.run()
    assert code == 1 and out["codes"] == ["read_failed"]
    assert world.acct.cancelled == [] and world.acct.submitted == []
    assert "a full page" in json.dumps(out)              # the adapter's own reason is kept (#285)


def test_a_client_error_is_named_by_type_only_in_a_failed_read(world):
    two_tracks(world)
    world.acct.list_boom = RuntimeError("echoed request detail")
    code, out = world.run()
    assert code == 1 and "echoed request detail" not in json.dumps(out) and "RuntimeError" in json.dumps(out)


def test_the_stop_flag_stops_the_flatten_and_leaves_the_bracket_legs_in_place(world):
    two_tracks(world)
    world.stop_path.write_text("stop")
    code, out = world.run()
    assert code == 1 and out["codes"] == ["stop_flag"] and out["sent"] is False
    assert world.acct.cancelled == [] and world.acct.submitted == []
    assert world.records()[-1]["payload"]["msg"] == "flatten_alert"      # the alert is all it wrote
    assert world.records()[-2]["kind"] == "fill"


def test_a_ledger_that_fails_its_hash_check_stops_the_flatten_before_anything_is_sent(world):
    two_tracks(world)
    lines = world.ledger_path.read_text().splitlines()
    lines[0] = lines[0].replace('"est_price":20.0', '"est_price":20.5')
    world.ledger_path.write_text("\n".join(lines) + "\n")
    code, out = world.run()
    assert code == 1 and out["codes"] == ["ledger_unreadable"]
    assert world.acct.cancelled == [] and world.acct.submitted == []


def test_a_broker_that_cannot_be_built_is_a_failure_that_sent_nothing(world):
    two_tracks(world)
    world.broker_boom = RuntimeError("no keys")
    code, out = world.run()
    assert code == 1 and out["codes"] == ["broker_unavailable"] and "no keys" not in json.dumps(out)


# ---- A10: safe to run twice ------------------------------------------------------------------------------------------

def test_a_second_run_does_nothing(world):
    two_tracks(world)
    assert world.run()[0] == 0
    sent_before = (list(world.acct.cancelled), list(world.acct.submitted))
    records_before = len(world.records())
    code, out = world.run()
    assert code == 0 and out["outcome"] == "nothing_to_do" and out["sent"] is False
    assert (world.acct.cancelled, world.acct.submitted) == sent_before
    assert len(world.records()) == records_before                # not even a note


def test_a_run_on_an_empty_pot_does_nothing(world):
    code, out = world.run()
    assert code == 0 and out["outcome"] == "nothing_to_do"
    assert world.acct.cancelled == [] and world.acct.submitted == [] and not world.ledger_path.exists()


# ---- A10: --dry --------------------------------------------------------------------------------------------------------

def test_dry_prints_what_it_would_do_and_sends_and_writes_nothing(world):
    two_tracks(world)
    before = world.ledger_path.read_bytes()
    code, out = world.run("--dry")
    assert code == 0 and out["outcome"] == "dry_run" and out["dry"] is True and out["sent"] is False
    assert [c["order_id"] for c in out["found"]["would_cancel"]] == ["s-p-AAA-1", "t-p-AAA-1"]
    assert out["found"]["would_sell"] == [{"symbol": "AAA", "qty": 20.0}]
    assert world.acct.cancelled == [] and world.acct.submitted == []
    assert world.ledger_path.read_bytes() == before


def test_dry_does_not_wait_for_the_flat_by_time_and_says_so(world, clock):
    two_tracks(world)
    clock.at(11, 0)
    code, out = world.run("--dry")
    assert code == 0 and out["outcome"] == "dry_run" and "time_gate_ignored" in out
    assert world.acct.cancelled == [] and world.acct.submitted == []


def test_dry_names_what_would_stop_the_real_run(world):
    two_tracks(world)
    world.stop_path.write_text("stop")
    code, out = world.run("--dry")
    assert code == 0 and out["would_refuse"] == ["stop_flag"]


def test_dry_on_a_closed_day_still_does_nothing(world):
    world.clock_answer = {**open_clock(), "market_day": False, "is_open": False}
    code, out = world.run("--dry")
    assert code == 0 and out["outcome"] == "market_closed" and world.built == 0


# ---- A10: the flat-by time and early closes -----------------------------------------------------------------------------

def test_before_the_flat_by_time_it_does_nothing(world, clock):
    two_tracks(world)
    clock.at(15, 49)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "too_early" and out["flat_by"] == "15:50" and out["close"] == "16:00"
    assert world.built == 0 and world.acct.cancelled == [] and world.acct.submitted == []


def test_at_the_flat_by_time_it_flattens(world, clock):
    two_tracks(world)
    clock.at(15, 50)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened"


def test_just_before_the_close_it_still_flattens(world, clock):
    two_tracks(world)
    clock.at(15, 59)
    assert world.run()[1]["outcome"] == "flattened"


def test_on_an_early_close_it_flattens_at_12_50_and_not_before(world, clock):
    two_tracks(world)
    world.clock_answer = open_clock("13:00")
    clock.at(12, 49)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "too_early" and out["flat_by"] == "12:50" and out["early_close"] is True
    assert world.acct.cancelled == []
    clock.at(12, 50)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened"


def test_on_an_early_close_day_the_normal_flat_by_time_is_too_late_not_the_trigger(world, clock):
    """At 15:50 on a 13:00 close the market is shut: it sends nothing, and fails if anything is still there."""
    two_tracks(world)
    world.clock_answer = {**open_clock("13:00"), "is_open": False}
    clock.at(15, 50)
    code, out = world.run()
    assert code == 1 and out["outcome"] == "left_after_close"
    assert world.acct.cancelled == [] and world.acct.submitted == []


def test_the_flat_by_time_is_read_from_the_config_not_retyped(world, clock, tmp_path):
    two_tracks(world)
    text = (ROOT / "config" / "daytrade.yaml").read_text().replace('flat_by: "15:50"', 'flat_by: "15:30"')
    p = tmp_path / "dt.yaml"
    p.write_text(text)
    world.deps.config_path = p
    clock.at(15, 30)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flattened" and out["flat_by"] == "15:30"


def test_after_the_close_it_sends_nothing_and_fails_loudly_if_anything_is_left(world, clock):
    two_tracks(world)
    world.clock_answer = {**open_clock(), "is_open": False}
    clock.at(16, 5)
    code, out = world.run()
    assert code == 1 and out["outcome"] == "left_after_close" and out["left"]["positions"] == {"AAA": 20.0}
    assert world.acct.cancelled == [] and world.acct.submitted == []


def test_after_the_close_with_nothing_left_it_is_a_clean_exit(world, clock):
    world.clock_answer = {**open_clock(), "is_open": False}
    clock.at(16, 5)
    code, out = world.run()
    assert code == 0 and out["outcome"] == "flat" and world.acct.submitted == []


# ---- A10: on a day the market is closed it does nothing --------------------------------------------------------------

def test_on_a_closed_day_it_does_nothing_at_all(world):
    two_tracks(world)
    world.clock_answer = {**open_clock(), "market_day": False, "is_open": False, "close": None, "open": None}
    code, out = world.run()
    assert code == 0 and out["outcome"] == "market_closed"
    assert world.built == 0 and world.acct.cancelled == [] and world.acct.submitted == []
    assert all(r["kind"] != "note" for r in world.records())     # nothing but the seeded order and fill


# ---- the clock it cannot read -------------------------------------------------------------------------------------------

def test_an_unreadable_clock_is_a_failure_that_sends_nothing(world):
    two_tracks(world)
    world.clock_answer = RuntimeError("secret detail that must not be printed")
    code, out = world.run()
    assert code == 1 and out["codes"] == ["clock_unreadable"] and "secret detail" not in json.dumps(out)
    assert world.built == 0 and world.acct.submitted == []


def test_a_clock_that_answers_for_another_day_is_a_failure(world):
    two_tracks(world)
    world.clock_answer = open_clock(day="2026-12-09")
    code, out = world.run()
    assert code == 1 and out["codes"] == ["clock_wrong_day"] and world.acct.submitted == []


@pytest.mark.parametrize("close", [None, "14:00", "16:30"])
def test_a_close_that_is_neither_16_00_nor_13_00_is_a_failure(world, close):
    two_tracks(world)
    world.clock_answer = {**open_clock(), "close": close}
    code, out = world.run()
    assert code == 1 and out["codes"] == ["unknown_close"] and world.acct.submitted == []


def test_a_market_that_is_not_open_between_flat_by_and_close_is_a_failure(world):
    two_tracks(world)
    world.clock_answer = {**open_clock(), "is_open": False}      # 15:50 and the clock says shut (a halt)
    code, out = world.run()
    assert code == 1 and out["codes"] == ["market_not_open"] and world.acct.submitted == []


def test_a_config_that_cannot_be_read_is_a_failure(world, tmp_path):
    world.deps.config_path = tmp_path / "missing.yaml"
    code, out = world.run()
    assert code == 1 and out["codes"] == ["config_unreadable"] and world.built == 0


# ---- paper only, no flag for an account, no network -------------------------------------------------------------------

@pytest.mark.parametrize("flag", [["--paper", "false"], ["--live"], ["--base-url", "https://api.alpaca.markets"],
                                  ["--account", "x"], ["--force"], ["--now", "2026-12-10T20:50:00Z"]])
def test_there_is_no_flag_for_a_live_account_or_to_skip_the_clock(world, flag):
    two_tracks(world)
    code, out = world.run(*flag)
    assert code == 2 and "error" in out and world.acct.submitted == [] and world.built == 0


def test_the_script_cannot_be_pointed_at_a_live_account():
    src = (ROOT / "scripts" / "daytrade_flatten.py").read_text(encoding="utf-8")
    assert "paper=True" in src and "paper=False" not in src and "paper=paper" not in src
    for word in ("BASE_URL", "base_url", "api.alpaca.markets"):
        assert word not in src, word
    assert not re.search(r"\blive\b", src, re.IGNORECASE)
    opts = {o for a in fl._parser()._actions for o in a.option_strings}
    assert opts == {"-h", "--help", "--ledger", "--dry"}


def test_the_broker_is_built_with_paper_true_and_the_configs_broker_name(monkeypatch, tmp_path):
    seen = {}

    class Rec:
        def __init__(self, *a, **k):
            seen["args"], seen["kw"] = a, k
    monkeypatch.setattr(fl, "AlpacaPaperBroker", Rec)
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    fl.default_broker(led, governor.load_limits(ROOT / "config" / "limits.yaml"), CFG, tmp_path / "STOP")
    assert seen["kw"]["paper"] is True and seen["kw"]["broker_name"] == "alpaca_paper_dt"
    assert "client" not in seen["kw"] and seen["args"][0] is led


def test_the_script_names_only_the_two_order_methods_it_needs():
    tree = ast.parse((ROOT / "scripts" / "daytrade_flatten.py").read_text(encoding="utf-8"))
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    assert {"cancel_by_id", "sell_by_prefix"} <= names
    assert not names & {"submit", "submit_bracket", "cancel_stale", "cancel_order_by_id", "submit_order"}


def test_importing_the_script_does_not_import_alpaca_py():
    code = "import sys; sys.path.insert(0, 'scripts'); import daytrade_flatten; assert 'alpaca' not in sys.modules"
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_the_default_ledger_is_in_a_git_ignored_folder():
    rel = fl.DEFAULT_LEDGER.relative_to(ROOT)
    assert subprocess.run(["git", "check-ignore", "-q", str(rel)], cwd=ROOT).returncode == 0


def test_an_unexpected_error_prints_its_type_only_and_exits_2(world):
    def boom():
        raise ValueError("secret detail that must not be printed")
    world.deps.now = boom
    code, out = world.run()
    assert code == 2 and out == {"error": "unexpected error", "error_type": "ValueError"}


# ---- A11: the workflow -------------------------------------------------------------------------------------------------

def _wf():
    return WORKFLOW.read_text(encoding="utf-8")


def test_the_workflow_exists_and_runs_the_script_on_a_schedule_on_weekdays():
    t = _wf()
    assert "name: daytrade-flatten" in t and "scripts/daytrade_flatten.py" in t
    crons = re.findall(r'^\s*- cron:\s*"([^"]+)"', t, re.M)
    assert crons and all(c.split()[2:] == ["*", "*", "1-5"] for c in crons)


def test_the_cron_covers_the_flat_by_time_in_both_winter_and_summer_time_on_both_kinds_of_close():
    """Every flat-by time (15:50 normal, 12:50 early) must have a cron slot before the close in EST and in EDT."""
    t = _wf()
    slots = set()
    for c in re.findall(r'^\s*- cron:\s*"([^"]+)"', t, re.M):
        mins, hours = c.split()[0], c.split()[1]
        for h in hours.split(","):
            for m in mins.split(","):
                slots.add((int(h), int(m)))
    for flat_by, close, name in [((15, 50), (16, 0), "normal"), ((12, 50), (13, 0), "early")]:
        for offset, season in [(5, "EST"), (4, "EDT")]:
            utc = [(h * 60 + m) for h, m in slots
                   if flat_by[0] * 60 + flat_by[1] <= h * 60 + m - offset * 60 < close[0] * 60 + close[1]]
            assert utc, f"no cron slot between flat-by and close on a {name} close in {season}"


def test_the_flat_by_times_the_cron_assumes_are_the_configs():
    assert CFG.flat_by_for() .strftime("%H:%M") == "15:50"
    assert CFG.flat_by_for(dtconfig.EARLY_CLOSE).strftime("%H:%M") == "12:50"


def test_the_workflow_is_gated_by_a_repository_variable_and_a_manual_run_is_a_dry_run_by_default():
    t = _wf()
    assert "vars.DAYTRADE_FLATTEN_ACTIVE" in t
    m = re.search(r"workflow_dispatch:.*?\n  schedule:", t, re.S)
    assert m and re.search(r"dry:.*?default: true", m.group(0), re.S)


def test_the_workflow_pushes_the_daytrade_ledger_branch_and_nothing_else():
    t = _wf()
    assert "git push origin HEAD:daytrade-ledger" in t
    pushes = re.findall(r"git push[^\n]*", t)
    assert pushes == ["git push origin HEAD:daytrade-ledger"]
    assert "paper-ledger" not in t and "paper-config" not in t and "daily-sim" not in t
    assert "python -m engine.ledger_branch" in t


def test_the_workflow_opens_one_issue_on_failure_and_comments_on_the_open_one_after():
    t = _wf()
    assert "gh issue create" in t and "gh issue comment" in t and "gh issue list" in t
    assert "issues: write" in t
    assert t.count("issues: write") == 1                           # on the alert job only


def test_the_workflow_keeps_its_secrets_on_the_step_and_its_permissions_minimal():
    t = _wf()
    head = t.split("\njobs:")[0]
    assert "secrets." not in head and "contents: read" in head
    assert t.count("contents: write") == 1                         # the persist job only
    assert "ALPACA_API_KEY" in t and "ALPACA_API_SECRET" in t
    assert re.search(r"^concurrency:\s*\n\s+group: daytrade-ledger\s*\n\s+cancel-in-progress: false", t, re.M)


def test_the_workflow_script_step_passes_the_dry_flag_only_when_asked():
    t = _wf()
    assert re.search(r'--dry', t) and "inputs.dry" in t
    assert "--live" not in t and "--paper" not in t


def test_the_workflow_passes_workflow_lint():
    r = subprocess.run(["node", "scripts/workflow-lint.mjs"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_daytrade_alerts_cli_writes_the_issue_files_for_a_failed_flatten_and_nothing_for_a_clean_one(world, tmp_path):
    import daytrade_alerts as alerts
    path = _alert_ledger(world)
    t, b = tmp_path / "t.txt", tmp_path / "b.txt"
    assert alerts.main(["--ledger", str(path), "--title-out", str(t), "--body-out", str(b)]) == 0
    assert "flatten-failed" in t.read_text() and "left_open" in b.read_text()
    t.unlink()
    clean = tmp_path / "clean.jsonl"
    clean.write_text("")
    assert alerts.main(["--ledger", str(clean), "--title-out", str(t), "--body-out", str(b)]) == alerts.NO_ALERT
    assert not t.exists()


# ---- 42.8 (A8): a stock flatten's order record carries why, with the flat-by time of the config -------------------------
sys.path.insert(0, str(ROOT / "tests"))
from ledger_fields import drop_added_fields  # noqa: E402


def _flat_orders(world):
    return [r["payload"] for r in world.records() if r["kind"] == "order" and "-f-" in r["payload"]["client_order_id"]]


def test_42_8_every_flatten_sell_carries_why(world):
    for n, (sym, q) in enumerate([("AAA", 20), ("BBB", 12)], start=1):
        world.seed_ledger(world.acct.bracket(sym, q, n=n))
    code, out = world.run()
    assert code == 0
    recs = _flat_orders(world)
    assert len(recs) == 2
    for r in recs:
        assert r["why"] == {"kind": "flatten", "rule": "flat_by 15:50 New York: sell every dt- position",
                            "at": "2026-12-10T20:50:00Z", "stop_price": None, "parent_client_order_id": None,
                            "source": "daytrade_flatten"}


def test_42_8_the_flat_by_time_in_why_is_the_one_the_config_gives_for_the_day(world, clock, tmp_path):
    two_tracks(world)
    world.clock_answer = open_clock("13:00")
    clock.at(12, 50)
    assert world.run()[0] == 0
    assert "flat_by 12:50 New York" in _flat_orders(world)[0]["why"]["rule"]
    # and from a changed config file, nothing is retyped in the script
    (tmp_path / "w2").mkdir()
    w2 = World(tmp_path / "w2", clock)
    text = (ROOT / "config" / "daytrade.yaml").read_text().replace('flat_by: "15:50"', 'flat_by: "15:30"')
    (tmp_path / "dt.yaml").write_text(text)
    w2.deps.config_path = tmp_path / "dt.yaml"
    w2.seed_ledger(w2.acct.bracket("AAA", 20))
    clock.at(15, 31)
    assert w2.run()[0] == 0
    assert "flat_by 15:30 New York" in _flat_orders(w2)[0]["why"]["rule"]


def test_42_8_without_why_the_request_and_the_records_are_the_same(tmp_path, clock, monkeypatch):
    monkeypatch.setattr(fl, "uuid", NS(uuid4=lambda: uuid.UUID(int=7)))
    runs = []
    for name, strip in (("with", False), ("without", True)):
        (tmp_path / name).mkdir()
        w = World(tmp_path / name, clock)
        two_tracks(w)
        if strip:
            monkeypatch.setattr(fl, "_flatten_why", lambda *a: None)
        assert w.run()[0] == 0
        runs.append((w.acct.submitted, w.records()))
    (sent_a, recs_a), (sent_b, recs_b) = runs
    assert sent_a == sent_b and sent_a and [r["kind"] for r in recs_a] == [r["kind"] for r in recs_b]
    assert any("why" in r["payload"] for r in recs_a) and not any("why" in r["payload"] for r in recs_b)
    def norm(rs):      # the seeded entry's id has a fresh uuid in each world; the chain hash covers the added field
        t = json.dumps([{k: v for k, v in r.items() if k not in ("hash", "prev_hash")} for r in rs], sort_keys=True)
        return re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", "U", t)
    assert norm(drop_added_fields(recs_a)) == norm(recs_b)
