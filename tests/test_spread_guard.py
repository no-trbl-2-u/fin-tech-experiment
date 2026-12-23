"""Spec 43, chunk 43.10 (A10): scripts/spread_guard.py closes what is due by date, writes the marks, reads the option
activities and halts on an assignment, exercise or expiry. Fake client, data and clock: no network, no keys, nothing is
ever sent to Alpaca. The real adapter and the real spread_order.py run on the fake client and write a real ledger."""
import ast
import io
import json
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import alpaca_adapter as aa  # noqa: E402
from engine import ledger as ledger_mod  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.spreadtrade import config as sconfig  # noqa: E402
from engine.spreadtrade import pot as spot  # noqa: E402
from engine.spreadtrade.quotes import LegQuote  # noqa: E402
import spread_guard as sg  # noqa: E402
import spread_order as so  # noqa: E402

UTC = timezone.utc
ENV = {"APCA_API_KEY_ID": "dummy-id-for-tests", "APCA_API_SECRET_KEY": "dummy-secret-for-tests"}
OPEN_AT = datetime(2026, 12, 17, 15, 30, tzinfo=UTC)       # Thursday 10:30 New York: inside the session window
GUARD_AT = datetime(2026, 12, 17, 20, 20, tzinfo=UTC)      # 15:20 New York: inside the guard window
BROKER = "alpaca_paper_osp"
CFG = sconfig.load()
EXPIRY = date(2027, 1, 15)


def occ(und, expiry, right, strike):
    return f"{und}{expiry:%y%m%d}{right[0].upper()}{int(strike * 1000):08d}"


CALL_L, CALL_S = occ("SPY", EXPIRY, "call", 717), occ("SPY", EXPIRY, "call", 722)
PUT_L, PUT_S = occ("SPY", EXPIRY, "put", 716), occ("SPY", EXPIRY, "put", 717)
CALL_KEY, PUT_KEY = "SPY|2027-01-15|call|717|722", "SPY|2027-01-15|put|716|717"


@pytest.fixture(autouse=True)
def _forget_alpaca_py():
    """Other tests assert that alpaca-py is not loaded unless a client needs it: forget what a test here loaded."""
    before = set(sys.modules)
    yield
    for m in set(sys.modules) - before:
        if m == "alpaca" or m.startswith("alpaca."):
            del sys.modules[m]


class Clock:
    def __init__(self, t):
        self.t = t


@pytest.fixture
def clock(monkeypatch):
    c = Clock(OPEN_AT)

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return c.t if tz else c.t.replace(tzinfo=None)

    monkeypatch.setattr(ledger_mod, "datetime", Frozen)
    return c


class Client:
    """Stands in for TradingClient: keeps two-leg orders, leaves them open unless told to fill them."""

    def __init__(self):
        self.orders, self.submitted, self.cancelled = {}, [], []
        self.n = 0
        self.fills = []              # (long price, short price) for the next submits, filled at once; None: leave open
        self.fill_on_lookup = None   # (long price, short price): the next lookup of an open order fills it
        self.boom = None

    def _leg(self, oid, i, g, qty):
        return NS(id=f"{oid}-{i}", symbol=g["symbol"], side=NS(value=g["side"]),
                  position_intent=NS(value=g["position_intent"]), filled_qty="0", filled_avg_price=None,
                  status=NS(value="accepted"), client_order_id=None, group_id=None, group_role=None, legs=None,
                  qty=str(qty), type=NS(value="limit"), filled_at=None, limit_price=None, stop_price=None)

    def submit_order(self, order_data):
        if self.boom:
            raise self.boom
        f = dict(order_data)
        self.submitted.append(f)
        self.n += 1
        oid = f"o-{self.n}"
        o = NS(id=oid, client_order_id=f["client_order_id"], status=NS(value="accepted"), filled_qty="0",
               filled_avg_price=None, symbol=None, side=None, group_id=None, group_role=None,
               type=NS(value="limit"), qty=str(f["qty"]), limit_price=f["limit_price"], stop_price=None,
               legs=[self._leg(oid, i, g, f["qty"]) for i, g in enumerate(f["legs"])])
        self.orders[oid] = o
        plan = self.fills.pop(0) if self.fills else None
        if plan is not None:
            self.fill(oid, *plan)
        return o

    def fill(self, oid, long_px, short_px, qty=None):
        o = self.orders[oid]
        q = int(o.qty) if qty is None else qty
        full = q >= int(o.qty)
        for lg, px in zip(o.legs, (long_px, short_px)):
            lg.filled_qty, lg.filled_avg_price = str(q), str(px)
            lg.filled_at = "2026-12-17T15:31:00+00:00"
            lg.status = NS(value="filled" if full else "partially_filled")
        o.filled_qty = str(q)
        o.status = NS(value="filled" if full else "partially_filled")

    def get_orders(self, filter=None):
        return list(self.orders.values())

    def get_order_by_id(self, oid, filter=None):
        return self.orders[oid]

    def get_order_by_client_id(self, coid):
        o = next(x for x in self.orders.values() if x.client_order_id == coid)
        if self.fill_on_lookup and o.status.value == "accepted":
            self.fill(o.id, *self.fill_on_lookup)
        return o

    def cancel_order_by_id(self, oid):
        self.cancelled.append(oid)
        o = self.orders[oid]
        if o.status.value in aa.FINAL_STATUSES:
            raise RuntimeError("cannot cancel")
        o.status = NS(value="canceled")


class World:
    def __init__(self, tmp, clock):
        self.tmp, self.clock = tmp, clock
        self.ledger_path = tmp / "osp-ledger.jsonl"
        self.client = Client()
        self.market_info = None
        self.activities = []              # what the account lists; an Exception is raised
        self.activity_calls = []
        self.quotes = {}                  # symbol -> (bid, ask, age)
        self.quote_error = None
        self.broker_error = None
        self.deps = sg.Deps(now=lambda: self.clock.t, market=self._market, leg_quotes=self._quotes,
                            activities=self._activities, make_broker=self._broker, sleep=lambda s: None,
                            polls=2, poll_wait=0, stop_path=tmp / "NOSTOP")
        self.q(CALL_L, "2.00", "2.02")
        self.q(CALL_S, "1.18", "1.22")
        self.q(PUT_L, "1.08", "1.12")
        self.q(PUT_S, "1.98", "2.02")

    def q(self, sym, bid, ask, age=2):
        self.quotes[sym] = (Decimal(bid), Decimal(ask), age)

    def drop(self, sym):
        self.quotes.pop(sym, None)

    def _market(self, now):
        if isinstance(self.market_info, Exception):
            raise self.market_info
        return self.market_info or {"is_open": True, "market_day": True,
                                    "date": now.astimezone(sg.NY).date().isoformat()}

    def _quotes(self, symbols, now):
        if self.quote_error:
            raise self.quote_error
        out = {}
        for s in symbols:
            if s in self.quotes:
                bid, ask, age = self.quotes[s]
                out[s] = LegQuote(s, bid, ask, (bid + ask) / 2, now - timedelta(seconds=age), float(age))
        return out

    def _activities(self, types, since, now):
        self.activity_calls.append((tuple(types), since))
        if isinstance(self.activities, Exception):
            raise self.activities
        return [dict(a) for a in self.activities]

    def _broker(self, ledger, limits, cfg, stop_path):
        if self.broker_error:
            raise self.broker_error
        br = aa.AlpacaPaperBroker(ledger, limits, cfg.pot_usd, paper=True, client=self.client, env=ENV,
                                  stop_path=stop_path, broker_name=cfg.broker)
        br._spread_builder = lambda f: dict(f)
        br._filter_builder = lambda **k: NS(**k)
        return br

    # -- running ---------------------------------------------------------------------------------------------
    def order(self, *args, at=None):
        """One spread_order.py command at `at` (default: the session time), with the same fakes."""
        saved = self.clock.t
        self.clock.t = at or OPEN_AT
        try:
            buf = io.StringIO()
            code = so.main(["--ledger", str(self.ledger_path), *args], env=ENV, out=buf, deps=so.Deps(
                now=lambda: self.clock.t, market=self._market, sessions=self._sessions, leg_quotes=self._quotes,
                open_interest=lambda s: (1000, date(2026, 12, 16)), daily_bars=lambda u, n: [],
                make_broker=self._broker, sleep=lambda s: None, polls=2, poll_wait=0, stop_path=self.tmp / "NOSTOP"))
            return json.loads(buf.getvalue()), code
        finally:
            self.clock.t = saved

    @staticmethod
    def _sessions(start, end):
        out, d = [], start
        while d <= end:
            if d.weekday() < 5 and d not in {date(2026, 12, 25), date(2027, 1, 1), date(2027, 1, 18)}:
                out.append(d)
            d += timedelta(days=1)
        return out

    def decision(self, name, **over):
        d = {"underlying": "SPY", "kind": "debit", "right": "call", "expiry": "2027-01-15", "long_strike": 717,
             "short_strike": 722, "limit_net": 0.80, "target_net": 2.0, "stop_net": 0.4, "exit_by": "2026-12-17",
             "reason": "Held the 20-day average on rising volume; a call debit spread into the range high.",
             "inputs": [{"kind": "bars", "ref": "SPY 1Day",
                         "time": (OPEN_AT - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")}],
             "written_at": (OPEN_AT - timedelta(seconds=5)).strftime("%Y-%m-%dT%H:%M:%SZ")}
        d.update(over)
        p = self.tmp / name
        p.write_text(json.dumps(d))
        return str(p)

    def open_debit(self, **over):
        """A filled call debit spread (entry 0.80, long 717 / short 722, 1 contract); due by `exit_by`."""
        self.client.fills = [("2.00", "1.20")]
        out, code = self.order("open", "--decision", self.decision("d.json", **over))
        assert code == 0 and out["outcome"] == "filled", out
        return out["unit"]

    def open_credit(self, **over):
        """A filled put credit spread (entry 0.90, long 716 / short 717, 1 contract)."""
        d = dict(kind="credit", right="put", long_strike=716, short_strike=717, limit_net=0.90, target_net=0.30,
                 stop_net=0.95)
        d.update(over)
        self.client.fills = [("1.10", "2.00")]
        out, code = self.order("open", "--decision", self.decision("c.json", **d))
        assert code == 0 and out["outcome"] == "filled", out
        return out["unit"]

    def guard(self, *args, at=GUARD_AT):
        self.clock.t = at
        buf = io.StringIO()
        code = sg.main(["--ledger", str(self.ledger_path), *args], env=ENV, out=buf, deps=self.deps)
        return json.loads(buf.getvalue()), code

    def records(self, kind=None):
        return [r for r in Ledger(self.ledger_path) if kind is None or r["kind"] == kind]

    def payloads(self, kind):
        return [r["payload"] for r in self.records(kind)]

    def notes(self, msg):
        return [p for p in self.payloads("note") if p.get("msg") == msg]

    def state(self):
        return spot.from_ledger(self.ledger_path, CFG, self.clock.t)


@pytest.fixture
def w(tmp_path, clock):
    return World(tmp_path, clock)


def activity(kind="OPASN", symbol=CALL_S, id="a-1", **kw):
    return {"id": id, "activity_type": kind, "symbol": symbol, "qty": "1", "date": "2026-12-17", **kw}


# ---- the window ----------------------------------------------------------------------------------------------------------

def test_before_guard_from_it_does_nothing_and_says_so(w):
    out, code = w.guard(at=datetime(2026, 12, 17, 19, 0, tzinfo=UTC))        # 14:00 New York
    assert code == 0 and out["outcome"] == "too_early" and "15:15" in out["note"]
    assert not w.ledger_path.exists() and w.client.submitted == [] and w.activity_calls == []


@pytest.mark.parametrize("info", [
    {"is_open": False, "market_day": True, "date": "2026-12-17"},      # after the close
    {"is_open": False, "market_day": False, "date": "2026-12-17"},     # a holiday or a weekend
    {"is_open": True, "market_day": True, "date": "2026-12-16"},       # a clock that answers for another day
])
def test_outside_the_window_it_does_nothing_and_says_so(w, info):
    w.market_info = info
    out, code = w.guard()
    assert code == 0 and out["outcome"] == "not_in_window"
    assert not w.ledger_path.exists() and w.client.submitted == [] and w.activity_calls == []


def test_an_unreadable_market_clock_is_a_failure_and_nothing_is_done(w):
    w.market_info = RuntimeError("down")
    out, code = w.guard()
    assert code == 1 and out["outcome"] == "failed" and "market_unreadable" in out["codes"]
    assert not w.ledger_path.exists() and w.activity_calls == []


def test_an_empty_pot_runs_and_records_a_guard_run(w):
    out, code = w.guard()
    assert code == 0 and out["outcome"] == "ran" and out["due"] == [] and out["codes"] == []
    n = w.notes("guard_run")
    assert len(n) == 1 and n[0]["broker"] == BROKER and n[0]["date"] == "2026-12-17" and n[0]["outcome"] == "ok"
    assert w.client.submitted == []


# ---- the close by date -----------------------------------------------------------------------------------------------------

def test_a_unit_due_today_is_closed_at_the_crossing_price_through_spread_order(w):
    key = w.open_debit()
    w.client.fills = [("2.00", "1.22")]
    out, code = w.guard()
    assert code == 0 and out["due"] == [key] and [c["unit"] for c in out["closed"]] == [key]
    assert out["closed"][0]["price"] == "0.78" and out["closed"][0]["outcome"] == "filled"
    sub = w.client.submitted[1]
    assert sub["order_class"] == "mleg" and sub["limit_price"] == -0.78 and sub["time_in_force"] == "day"
    assert [g["position_intent"] for g in sub["legs"]] == ["sell_to_close", "buy_to_close"]
    assert w.state().units == () and w.state().cash == Decimal("1998.00")
    req = w.notes("close_request")[0]                        # the order script's own record comes first
    assert req["unit"] == key and "guard: exit_by 2026-12-17" in req["reason"]
    gr = w.notes("guard_run")[-1]
    assert gr["closed"][0]["unit"] == key and gr["codes"] == [] and gr["outcome"] == "ok"


def test_the_guard_writes_the_marks_of_every_open_unit(w):
    key = w.open_debit(exit_by="2026-12-18")
    out, code = w.guard()
    assert code == 0 and out["due"] == [] and w.client.submitted[1:] == []
    m = w.notes("marks")[-1]
    assert m["units"][key]["basis"] == "quote" and m["units"][key]["value"] == pytest.approx(0.81)
    assert w.state().units[0].mark_basis == "quote"


def test_a_unit_between_its_stop_and_its_target_before_its_date_is_left_alone(w):
    key = w.open_debit(exit_by="2026-12-18")
    w.q(CALL_L, "3.00", "3.02")                              # mark 1.81, under the target 2.0
    out, code = w.guard()
    assert code == 0 and out["due"] == [] and out["closed"] == [] and len(w.client.submitted) == 1
    assert w.state().units[0].key == key


# the owner, 2026-12-23: the guard also closes at the target or the stop, for a session that died after its entry

def _levels(w, key):
    u = next(u for u in w.state().units if u.key == key)
    return u.target_net, u.stop_net


def test_a_debit_unit_at_its_target_is_closed_before_its_date(w):
    key = w.open_debit(exit_by="2026-12-18")
    target, _stop = _levels(w, key)
    w.q(CALL_L, str(target + Decimal("1.19")), str(target + Decimal("1.21")))     # net mid exactly the target
    w.client.fills = [("3.19", "1.22")]
    out, code = w.guard()
    assert code == 0 and out["due"] == [key] and out["closed"][0]["outcome"] == "filled" and w.state().units == ()
    req = w.notes("close_request")[0]
    assert "reached target_net" in req["reason"] and "exit_by" not in req["reason"]
    assert req["why"]["kind"] == "target" and req["why"]["source"] == "guard"


def test_a_debit_unit_at_its_stop_is_closed_before_its_date(w):
    key = w.open_debit(exit_by="2026-12-18")
    _target, stop = _levels(w, key)
    w.q(CALL_L, str(stop + Decimal("1.19")), str(stop + Decimal("1.21")))
    w.client.fills = [("1.60", "1.22")]
    out, code = w.guard()
    assert code == 0 and out["due"] == [key] and w.state().units == ()
    assert w.notes("close_request")[0]["why"]["kind"] == "stop"


@pytest.mark.parametrize("side,kind", [(0, "target"), (1, "stop")])
def test_a_credit_unit_at_its_target_or_its_stop_is_closed_before_its_date(w, side, kind):
    key = w.open_credit(exit_by="2026-12-18")
    level = _levels(w, key)[side]                            # what it costs to buy back
    w.q(PUT_L, "1.00", "1.02")
    w.q(PUT_S, str(level + 1), str(level + Decimal("1.02")))
    w.client.fills = [("1.00", str(level + Decimal("1.02")))]
    out, code = w.guard()
    assert code == 0 and out["due"] == [key] and w.state().units == ()
    assert w.notes("close_request")[0]["why"]["kind"] == kind


@pytest.mark.parametrize("how", ["stale", "missing", "feed_down"])
def test_a_target_or_stop_is_never_judged_on_old_or_missing_quotes(w, how):
    key = w.open_debit(exit_by="2026-12-18")
    if how == "stale":
        w.q(CALL_L, "4.50", "4.52", age=900)
    elif how == "missing":
        w.drop(CALL_L)
    else:
        w.quote_error = RuntimeError("feed down")
    out, code = w.guard()
    assert out["due"] == [] and out["closed"] == [] and len(w.client.submitted) == 1
    assert any(key in x and "not checked" in x for x in out["warnings"])


def test_dry_names_a_unit_at_its_stop_and_sends_nothing(w):
    key = w.open_debit(exit_by="2026-12-18")
    _target, stop = _levels(w, key)
    w.q(CALL_L, str(stop + Decimal("1.19")), str(stop + Decimal("1.21")))
    out, code = w.guard("--dry")
    assert code == 0 and out["due"] == [key] and out["would_close"][0]["unit"] == key
    assert len(w.client.submitted) == 1


def test_a_unit_past_its_exit_by_is_closed_on_the_next_market_day(w):
    key = w.open_debit()
    w.client.fills = [("2.00", "1.22")]
    out, code = w.guard(at=datetime(2026, 12, 18, 20, 20, tzinfo=UTC))
    assert code == 0 and out["due"] == [key] and out["closed"][0]["outcome"] == "filled"


def test_a_credit_unit_is_closed_by_paying_the_crossing_price_rounded_up(w):
    key = w.open_credit()
    w.client.fills = [("1.08", "2.02")]
    out, code = w.guard()
    assert code == 0 and out["closed"][0]["unit"] == key and out["closed"][0]["price"] == "0.94"
    assert w.client.submitted[1]["limit_price"] == 0.94      # a close of a credit unit pays
    assert w.state().units == ()


def test_each_due_unit_is_closed_and_a_second_run_finds_nothing_to_do(w):
    w.open_debit()
    w.open_credit()
    w.client.fills = [("2.00", "1.22"), ("1.08", "2.02")]
    out, code = w.guard()
    assert code == 0 and len(out["closed"]) == 2 and w.state().units == ()
    sent = len(w.client.submitted)
    out, code = w.guard()
    assert code == 0 and out["due"] == [] and len(w.client.submitted) == sent
    assert len(w.notes("guard_run")) == 2


def test_a_worthless_unit_is_noted_and_the_guard_goes_on_to_the_next(w):
    debit = w.open_debit()
    credit = w.open_credit()
    w.q(CALL_L, "0.00", "0.01")
    w.q(CALL_S, "0.00", "0.02")
    w.client.fills = [("1.08", "2.02")]
    out, code = w.guard()
    assert code == 1 and "due_left" in out["codes"]
    assert [s["unit"] for s in out["skipped"]] == [debit] and out["skipped"][0]["code"] == "worthless_unit"
    assert [c["unit"] for c in out["closed"]] == [credit]
    n = w.notes("guard_close_skipped")
    assert len(n) == 1 and n[0]["unit"] == debit and n[0]["code"] == "worthless_unit" and n[0]["broker"] == BROKER
    assert [u.key for u in w.state().units] == [debit]       # left to expire; the governor was never loosened
    assert w.notes("guard_run")[-1]["outcome"] == "needs_owner"


@pytest.mark.parametrize("how", ["missing", "stale", "crossed", "feed_down"])
def test_a_unit_with_no_usable_quotes_is_noted_not_closed(w, how):
    key = w.open_debit()
    if how == "missing":
        w.drop(CALL_S)
    elif how == "stale":
        w.q(CALL_L, "2.00", "2.02", age=900)
    elif how == "crossed":
        w.q(CALL_L, "2.05", "2.00")
    else:
        w.quote_error = RuntimeError("feed down")
    out, code = w.guard()
    assert code == 1 and out["skipped"][0]["code"] == "no_quotes" and len(w.client.submitted) == 1
    assert w.notes("guard_close_skipped")[0]["unit"] == key and w.state().units[0].qty == 1


def test_a_close_that_spread_order_refuses_is_noted_and_the_next_unit_is_tried(w):
    a, b = w.open_debit(), w.open_credit()
    w.broker_error = RuntimeError("no broker")
    out, code = w.guard()
    assert code == 1 and sorted(s["unit"] for s in out["skipped"]) == sorted([a, b])
    assert all("broker_unavailable" in s["codes"] for s in out["skipped"])
    assert len(w.notes("guard_close_skipped")) == 2 and len(w.client.submitted) == 2
    assert "refresh_failed" in out["codes"]


def test_a_close_the_governor_refuses_is_noted_and_never_loosened(w, monkeypatch):
    key = w.open_debit()
    monkeypatch.setattr(so.governor, "check_spread", lambda *a, **k: so.governor.Decision(False, ["test: refused"]))
    out, code = w.guard()
    assert code == 1 and out["skipped"][0]["codes"] == ["governor"] and len(w.client.submitted) == 1
    assert w.state().units[0].key == key


def test_a_close_that_does_not_fill_is_reported_and_exits_one(w):
    key = w.open_debit()
    w.client.fills = []                                      # the close order rests unfilled
    out, code = w.guard()
    assert code == 1 and out["pending"][0]["unit"] == key and out["pending"][0]["outcome"] == "pending"
    assert "due_left" in out["codes"] and len(w.client.submitted) == 2 and w.state().units[0].qty == 1


def test_an_unfilled_close_left_from_earlier_is_cancelled_by_id_and_sent_again(w):
    key = w.open_debit()
    w.client.fills = []
    out, code = w.order("close", "--unit", key, "--limit-net", "0.60", at=GUARD_AT)
    assert code == 0 and out["outcome"] == "pending"
    first = out["client_order_id"]
    w.client.fills = [("2.00", "1.22")]
    out, code = w.guard()
    assert code == 0 and out["cancels"][0]["client_order_id"] == first and out["cancels"][0]["outcome"] == "cancelled"
    assert out["closed"][0]["unit"] == key and len(w.client.submitted) == 3 and w.state().units == ()


def test_a_part_filled_close_order_is_never_cancelled(w):
    w.q(CALL_L, "1.19", "1.21")
    w.q(CALL_S, "0.99", "1.01")
    w.client.fills = [("1.20", "1.00")]
    out, _ = w.order("open", "--decision", w.decision("big.json", limit_net=0.2, target_net=1.0, stop_net=0.1))
    assert out["outcome"] == "filled", out
    key, qty = out["unit"], out["qty"]
    assert qty >= 2
    w.client.fills = []
    out, code = w.order("close", "--unit", key, "--limit-net", "0.60", at=GUARD_AT)
    assert code == 0 and out["outcome"] == "pending"
    w.client.fill(sorted(w.client.orders)[-1], "1.19", "1.01", qty=1)       # one contract of the close fills
    out, code = w.guard()
    assert code == 1 and w.client.cancelled == [] and "due_left" in out["codes"]
    assert w.state().units[0].qty == qty - 1


# ---- the close-price rule --------------------------------------------------------------------------------------------------

NOW = GUARD_AT


def lq(sym, bid, ask, age=0):
    b, a = Decimal(bid), Decimal(ask)
    return LegQuote(sym, b, a, (b + a) / 2, NOW - timedelta(seconds=age), float(age))


@pytest.mark.parametrize("kind,long_q,short_q,width,want", [
    ("debit", ("2.00", "2.02"), ("1.18", "1.22"), 5, "0.78"),
    ("debit", ("2.005", "2.02"), ("1.18", "1.22"), 5, "0.78"),          # rounded down to whole cents
    ("debit", ("2.00", "2.02"), ("1.18", "1.20"), 5, "0.80"),
    ("debit", ("0.01", "0.04"), ("0.00", "0.02"), 5, "0.01"),           # crossing below a cent: kept at 0.01, the mark is above 0
    ("debit", ("9.00", "9.10"), ("1.00", "1.10"), 5, "4.99"),           # never at or above the width
    ("credit", ("1.08", "1.12"), ("1.98", "2.02"), 1, "0.94"),
    ("credit", ("1.08", "1.12"), ("1.981", "2.021"), 1, "0.95"),        # rounded up to whole cents
    ("credit", ("0.00", "0.03"), ("0.01", "0.02"), 1, "0.02"),
    ("credit", ("0.10", "0.12"), ("4.00", "4.10"), 5, "4.00"),
    ("credit", ("0.00", "0.02"), ("5.10", "5.20"), 5, "4.99"),          # buying back costs the width or more: capped below it
])
def test_close_price_rule(kind, long_q, short_q, width, want):
    p, code, detail = sg.close_price(CFG, kind, width, lq("L", *long_q), lq("S", *short_q), NOW)
    assert code is None and p == Decimal(want) and p == p.quantize(Decimal("0.01"))
    assert 0 < p < width


def test_close_price_clamp_is_reported():
    p, _, detail = sg.close_price(CFG, "debit", 5, lq("L", "9.00", "9.10"), lq("S", "1.00", "1.10"), NOW)
    assert detail["clamped"] is True
    p, _, detail = sg.close_price(CFG, "debit", 5, lq("L", "2.00", "2.02"), lq("S", "1.18", "1.22"), NOW)
    assert detail["clamped"] is False


def test_close_price_worthless_and_no_quotes():
    assert sg.close_price(CFG, "debit", 5, lq("L", "0.00", "0.01"), lq("S", "0.00", "0.02"), NOW)[1] == "worthless_unit"
    assert sg.close_price(CFG, "debit", 5, None, lq("S", "1", "1.1"), NOW)[1:2] == ("no_quotes",)
    assert sg.close_price(CFG, "debit", 5, lq("L", "2", "2.1", age=999), lq("S", "1", "1.1"), NOW)[1] == "no_quotes"
    assert sg.close_price(CFG, "debit", 5, lq("L", "2.1", "2"), lq("S", "1", "1.1"), NOW)[1] == "no_quotes"
    # a credit unit is never worthless: buying it back costs at least a cent
    assert sg.close_price(CFG, "credit", 1, lq("L", "0.00", "0.01"), lq("S", "0.00", "0.01"), NOW)[0] == Decimal("0.01")


# ---- assignment, exercise and expiry ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", ["OPASN", "OPEXC", "OPEXP"])
def test_an_activity_on_a_leg_of_the_pot_halts_it(w, kind):
    key = w.open_debit(exit_by="2026-12-18")
    w.activities = [activity(kind)]
    out, code = w.guard()
    assert code == 1 and "assignment_seen" in out["codes"]
    n = w.notes("assignment_seen")
    assert len(n) == 1 and n[0]["broker"] == BROKER and n[0]["unit"] == key and n[0]["activity"]["activity_type"] == kind
    assert n[0]["activity"]["id"] == "a-1" and n[0]["symbol"] == CALL_S
    s = w.state()
    assert s.halt_latched and s.halt_reason == "assignment_seen"
    assert any(p.get("latch") == "halt" and p.get("broker") == BROKER for p in w.payloads("note"))   # the latch note
    assert w.notes("guard_run")[-1]["assignments"][0]["unit"] == key
    assert w.client.submitted[1:] == []                      # no stock order, no option order: the owner decides


def test_the_activity_query_asks_for_the_three_types_from_before_the_first_order(w):
    w.open_debit(exit_by="2026-12-18")
    w.guard()
    types, since = w.activity_calls[0]
    assert types == ("OPASN", "OPEXC", "OPEXP") and since == date(2026, 12, 16)


def test_an_activity_is_booked_once(w):
    w.open_debit(exit_by="2026-12-18")
    w.activities = [activity()]
    w.guard()
    out, code = w.guard()
    assert code == 0 and out["activities"]["new"] == [] and len(w.notes("assignment_seen")) == 1
    w.activities = [activity(), activity("OPEXP", PUT_S, id="a-2")]
    w.open_credit(exit_by="2026-12-18")
    out, code = w.guard()
    assert code == 1 and len(w.notes("assignment_seen")) == 2


def test_an_activity_on_a_symbol_the_pot_never_traded_is_reported_not_booked(w):
    w.open_debit(exit_by="2026-12-18")
    w.activities = [activity(symbol=occ("QQQ", EXPIRY, "call", 500))]
    out, code = w.guard()
    assert code == 0 and w.notes("assignment_seen") == [] and len(out["activities"]["other"]) == 1
    assert not w.state().halt_latched and any("none of this pot's legs" in x for x in out["warnings"])


def test_activities_that_cannot_be_read_are_loud_and_the_closes_still_run(w):
    key = w.open_debit()
    w.activities = RuntimeError("down")
    w.client.fills = [("2.00", "1.22")]
    out, code = w.guard()
    assert code == 1 and "activities_unreadable" in out["codes"] and out["activities"]["error_type"] == "RuntimeError"
    assert out["closed"][0]["unit"] == key


def test_an_assignment_does_not_stop_a_due_close(w):
    a = w.open_debit()
    w.open_credit(exit_by="2026-12-18")
    w.activities = [activity(symbol=PUT_S)]                  # the credit unit's leg
    w.client.fills = [("2.00", "1.22")]
    out, code = w.guard()
    assert code == 1 and out["closed"][0]["unit"] == a and w.state().halt_latched


def test_with_no_orders_there_is_nothing_to_match_and_the_account_is_not_asked(w):
    out, code = w.guard()
    assert code == 0 and out["activities"]["read"] is False and w.activity_calls == []


# ---- dry -----------------------------------------------------------------------------------------------------------------------

def test_dry_sends_nothing_and_writes_one_dry_run_note_only(w):
    key = w.open_debit()
    w.activities = [activity()]
    before = [r["kind"] for r in w.records()]
    out, code = w.guard("--dry")
    assert out["outcome"] == "dry_run" and out["would_close"][0]["unit"] == key and out["closed"] == []
    assert len(w.client.submitted) == 1 and out["activities"]["new"][0]["unit"] == key
    assert w.notes("assignment_seen") == [] and w.notes("guard_run") == [] and w.notes("marks") == []
    new = w.records()[len(before):]
    assert {(r["kind"], r["payload"]["msg"]) for r in new} == {("note", "dry_run")}   # the close's and the guard's
    assert w.notes("dry_run")[-1]["command"] == "guard"
    assert w.state().units[0].qty == 1


def test_dry_ignores_the_window_and_says_so(w):
    out, code = w.guard("--dry", at=datetime(2026, 12, 17, 15, 0, tzinfo=UTC))
    assert out["outcome"] == "dry_run" and "time_gate_ignored" in out and code == 0


# ---- the ledger and the rest -------------------------------------------------------------------------------------------------

def test_a_ledger_that_fails_its_hash_check_stops_the_run(w):
    w.open_debit()
    lines = w.ledger_path.read_bytes().split(b"\n")
    rec = json.loads(lines[0])
    rec["payload"] = {"x": 1}
    lines[0] = json.dumps(rec).encode()
    w.ledger_path.write_bytes(b"\n".join(lines))
    out, code = w.guard()
    assert code == 1 and out["outcome"] == "failed" and "ledger_unreadable" in out["codes"]
    assert len(w.client.submitted) == 1


def test_a_config_that_cannot_be_read_is_a_failure(w, tmp_path):
    w.deps.config_path = tmp_path / "none.yaml"
    out, code = w.guard()
    assert code == 1 and "config_unreadable" in out["codes"]


def test_usage_errors_exit_2(w):
    buf = io.StringIO()
    assert sg.main(["--nope"], env=ENV, out=buf, deps=w.deps) == 2 and "usage" in json.loads(buf.getvalue())["error"]


def test_the_shipped_config_and_limits_are_unchanged_by_a_run(w):
    before = (so.LIMITS_PATH.read_bytes(), sconfig.CONFIG_PATH.read_bytes())
    w.open_debit()
    w.guard()
    w.guard("--dry")
    assert (so.LIMITS_PATH.read_bytes(), sconfig.CONFIG_PATH.read_bytes()) == before


# ---- the script's own hygiene --------------------------------------------------------------------------------------------------

SRC = (ROOT / "scripts" / "spread_guard.py").read_text()


def test_the_guard_imports_no_other_pot_and_no_other_pot_imports_it():
    tree = ast.parse(SRC)
    names = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names += [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            names.append(n.module or "")
    assert not [x for x in names if "cryptotrade" in x or "daytrade" in x]
    for other in ("crypto_flatten.py", "crypto_order.py", "daytrade_order.py"):
        assert "spread_guard" not in (ROOT / "scripts" / other).read_text()


def test_the_guard_sends_only_through_the_order_script_and_never_cancels_stale():
    tree = ast.parse(SRC)
    attrs = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    assert not {"submit", "submit_spread", "submit_order", "cancel_stale", "cancel_by_id", "cancel_order_by_id",
                "submit_bracket", "close_all_positions", "cancel_orders"} & attrs
    assert "AlpacaPaperBroker" not in SRC and "TradingClient(" in SRC       # the client is only for the activity read


def test_the_guard_never_names_a_key_or_an_endpoint_variable_and_is_paper_only():
    for name in ("ALPACA_API_KEY", "ALPACA_API_SECRET", "ALPACA_API_BASE_URL", "APCA_API"):
        assert name not in SRC
    assert "paper=True" in SRC and "paper=False" not in SRC and "live" not in SRC.lower().replace("deliver", "")


def test_no_limit_number_is_hard_coded_in_the_guard():
    for needle in ("0.05", "75", "2000", "500000000", "spread_max_loss_pct *", "* 0.5", "0.10"):
        assert needle not in SRC.replace("1500", "")


def test_the_guard_close_says_exit_by_from_the_guard(w):                                 # spec 42, 42.?osp-close-why
    key = w.open_debit()
    w.client.fills = [("2.00", "1.22")]
    w.guard()
    why = w.notes("close_request")[0]["why"]
    assert why["kind"] == "exit_by" and why["source"] == "guard" and why["exit_by"] == "2026-12-17"
