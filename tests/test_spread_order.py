"""Spec 43, chunks 43.8 and 43.9 (A8, A9): scripts/spread_order.py is the only way an options spread paper order is
sent. Fake client, data and clock: no network, no keys, nothing is ever sent to Alpaca. The real adapter runs on the
fake client and writes a real ledger."""
import ast
import io
import json
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import alpaca_adapter as aa  # noqa: E402
from engine import ledger as ledger_mod  # noqa: E402
from engine.governor import spread_key  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.spreadtrade import config as sconfig  # noqa: E402
from engine.spreadtrade import pot as spot  # noqa: E402
from engine.spreadtrade.quotes import LegQuote  # noqa: E402
import spread_order as cli  # noqa: E402

UTC = timezone.utc
ENV = {"APCA_API_KEY_ID": "dummy-id-for-tests", "APCA_API_SECRET_KEY": "dummy-secret-for-tests"}
NOW = datetime(2026, 12, 17, 15, 30, tzinfo=UTC)        # Thursday, 10:30 New York
BROKER = "alpaca_paper_osp"
CFG = sconfig.load()
HOLIDAYS = {date(2026, 12, 25), date(2027, 1, 1), date(2027, 1, 18)}


def occ(und, expiry, right, strike):
    return f"{und}{expiry:%y%m%d}{right[0].upper()}{int(strike * 1000):08d}"


class Clock:
    def __init__(self, t):
        self.t = t

    def advance(self, **kw):
        self.t += timedelta(**kw)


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
        self.quote_error = None
        self.oi = 1000
        self.bars = [{"close": 100, "volume": 10_000_000}] * 20
        self.quote_age = 2
        self.leg_mids = {}              # symbol -> (bid, ask)
        self.sessions_error = None
        self.limits_path = cli.LIMITS_PATH
        self.stop_path = tmp / "NOSTOP"
        self.polls = 2
        self.deps = cli.Deps(now=lambda: self.clock.t, market=self._market, sessions=self._sessions,
                             leg_quotes=self._quotes, open_interest=self._oi, daily_bars=self._bars,
                             make_broker=self._broker, sleep=lambda s: None, polls=2, poll_wait=0,
                             stop_path=tmp / "NOSTOP")
        self.set_quotes(SPY_LONG, "1.98", "2.02")
        self.set_quotes(SPY_SHORT, "1.18", "1.22")

    # -- the fakes -------------------------------------------------------------------------------------------
    def _market(self, now):
        if isinstance(self.market_info, Exception):
            raise self.market_info
        return self.market_info or {"is_open": True, "market_day": True, "date": now.astimezone(cli.NY).date().isoformat()}

    def _sessions(self, start, end):
        if self.sessions_error:
            raise self.sessions_error
        out, d = [], start
        while d <= end:
            if d.weekday() < 5 and d not in HOLIDAYS:
                out.append(d)
            d += timedelta(days=1)
        return out

    def set_quotes(self, sym, bid, ask, age=None):
        self.leg_mids[sym] = (Decimal(bid), Decimal(ask), self.quote_age if age is None else age)

    def pair(self, long_k, short_k, long_mid, short_mid, right="call", expiry=date(2027, 1, 15)):
        """Quotes for both legs of a strike pair, a cent either side of each mid."""
        for k, mid in ((long_k, long_mid), (short_k, short_mid)):
            m = Decimal(str(mid))
            self.set_quotes(occ("SPY", expiry, right, k), str(m - Decimal("0.02")), str(m + Decimal("0.02")))

    def drop_quote(self, sym):
        self.leg_mids.pop(sym, None)

    def _quotes(self, symbols, now):
        if self.quote_error:
            raise self.quote_error
        out = {}
        for s in symbols:
            if s in self.leg_mids:
                bid, ask, age = self.leg_mids[s]
                out[s] = LegQuote(s, bid, ask, (bid + ask) / 2, now - timedelta(seconds=age), float(age))
        return out

    def _oi(self, symbol):
        if isinstance(self.oi, Exception):
            raise self.oi
        return self.oi, date(2026, 12, 16)

    def _bars(self, underlying, now):
        if isinstance(self.bars, Exception):
            raise self.bars
        return self.bars

    def _broker(self, ledger, limits, cfg, stop_path):
        br = aa.AlpacaPaperBroker(ledger, limits, cfg.pot_usd, paper=True, client=self.client, env=ENV,
                                  stop_path=stop_path, broker_name=cfg.broker)
        br._spread_builder = lambda f: dict(f)
        br._filter_builder = lambda **k: NS(**k)
        return br

    # -- running -----------------------------------------------------------------------------------------------
    def run(self, *args):
        self.deps.polls = self.polls
        self.deps.limits_path = self.limits_path
        buf = io.StringIO()
        code = cli.main(["--ledger", str(self.ledger_path), *args], env=ENV, out=buf, deps=self.deps)
        return json.loads(buf.getvalue()), code

    def records(self, kind=None):
        return [r for r in Ledger(self.ledger_path) if kind is None or r["kind"] == kind]

    def kinds(self):
        return [r["kind"] for r in self.records()]

    def payloads(self, kind):
        return [r["payload"] for r in self.records(kind)]

    def notes(self, msg):
        return [p for p in self.payloads("note") if p.get("msg") == msg]

    def state(self):
        return spot.from_ledger(self.ledger_path, CFG, self.clock.t)

    # -- decision files ----------------------------------------------------------------------------------------
    def decision(self, name="decision.json", **over):
        d = {"underlying": "SPY", "kind": "debit", "right": "call", "expiry": "2027-01-15", "long_strike": 717,
             "short_strike": 722, "limit_net": 0.80, "target_net": 2.0, "stop_net": 0.4, "exit_by": "2027-01-14",
             "reason": "Held the 20-day average on rising volume; a call debit spread into the range high.",
             "inputs": [{"kind": "bars", "ref": "SPY 1Day",
                         "time": (self.clock.t - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")}],
             "written_at": (self.clock.t - timedelta(seconds=5)).strftime("%Y-%m-%dT%H:%M:%SZ")}
        d.update(over)
        p = self.tmp / name
        p.write_text(json.dumps(d))
        return str(p)

    def credit_decision(self, name="credit.json", **over):
        d = dict(kind="credit", right="put", long_strike=716, short_strike=717, limit_net=0.90, target_net=0.30,
                 stop_net=0.95)
        d.update(over)
        return self.decision(name, **d)

    def seed(self, qty=1, entry=0.8, kind="debit", right="call", long_k=717, short_k=722, expiry="2027-01-15",
             exit_by="2027-01-14", fills=True, target=2.0, stop=0.4, coid=None):
        """Write an order and its fill straight into the ledger (a unit held since `clock.t`). Returns the key."""
        led = Ledger(self.ledger_path)
        exp = date.fromisoformat(expiry)
        key = spread_key({"underlying": "SPY", "expiry": expiry, "right": right, "long_strike": long_k,
                          "short_strike": short_k})
        coid = coid or f"osp-2026-12-17-{len(list(led)) + 1}-seed{long_k}"
        width = abs(long_k - short_k)
        so = aa.SpreadOrder(
            unit=key, underlying="SPY", expiry=expiry, right=right, long_symbol=occ("SPY", exp, right, long_k),
            short_symbol=occ("SPY", exp, right, short_k), long_strike=float(long_k), short_strike=float(short_k),
            qty=qty, net_side=kind, limit_net=entry, intent="open", coid=coid,
            max_loss_usd=qty * 100 * (entry if kind == "debit" else width - entry), target_net=target,
            stop_net=stop, exit_by=exit_by)
        led.append("order", so.to_payload(BROKER))
        if fills:
            led.append("fill", {"client_order_id": coid, "intent": "open", "unit": key, "qty": qty, "net_side": kind,
                                "net_price": entry, "long_price": entry + 1, "short_price": 1.0, "fees_usd": 0.0,
                                "filled_at": self.clock.t.isoformat(), "broker": BROKER})
        return key

    def mark(self, key, value, basis="quote"):
        Ledger(self.ledger_path).append("note", {"msg": "marks", "at": self.clock.t.isoformat(),
                                                  "units": {key: {"value": value, "long_mid": 1.0, "short_mid": 0.5,
                                                                  "basis": basis}}, "shadow": {}, "broker": BROKER})


SPY_LONG = occ("SPY", date(2027, 1, 15), "call", 717)
SPY_SHORT = occ("SPY", date(2027, 1, 15), "call", 722)
SPY_KEY = "SPY|2027-01-15|call|717|722"
PUT_LONG = occ("SPY", date(2027, 1, 15), "put", 716)
PUT_SHORT = occ("SPY", date(2027, 1, 15), "put", 717)
PUT_KEY = "SPY|2027-01-15|put|716|717"


@pytest.fixture
def w(tmp_path, clock):
    return World(tmp_path, clock)


# ---- status ----------------------------------------------------------------------------------------------------------------

def test_status_of_a_fresh_pot_writes_nothing(w):
    out, code = w.run("status")
    assert code == 0 and out["ok"] and out["command"] == "status"
    assert out["cash"] == "2000.0" and out["equity"] == "2000.0" and out["units"] == [] and out["pending"] == []
    assert out["latches"] == {"daily_loss_stop": False, "derisk": False, "halt": False}
    assert out["in_session"] is True and out["now_ny"].startswith("2026-12-17T10:30:00")
    assert out["market"]["is_open"] is True and out["entries_blocked"] is False
    assert Decimal(out["rooms"]["one_spread_usd"]) == 100 and Decimal(out["rooms"]["open_risk_left_usd"]) == 1500
    assert not w.ledger_path.exists()


def test_status_lists_each_unit_with_mark_target_stop_exit_by_and_what_is_due(w):
    a = w.seed(qty=2, entry=1.0, exit_by="2026-12-17", long_k=717, short_k=722)       # exit_by is today
    b = w.seed(qty=1, entry=1.0, long_k=700, short_k=705)
    c = w.seed(qty=1, entry=1.0, long_k=690, short_k=695)
    w.mark(a, 1.2)
    w.mark(b, 2.5)             # at or above the target of 2.0
    w.mark(c, 0.3)             # at or below the stop of 0.4
    out, code = w.run("status")
    rows = {u["unit"]: u for u in out["units"]}
    assert code == 0 and len(rows) == 3
    ra = rows[a]
    assert (ra["qty"], ra["mark"], ra["target_net"], ra["stop_net"], ra["exit_by"]) == (2, "1.2", "2.0", "0.4",
                                                                                      "2026-12-17")
    assert ra["due"] == ["exit_by"] and rows[b]["due"] == ["target"] and rows[c]["due"] == ["stop"]
    assert sorted(out["due_now"]) == sorted([a, b, c])


def test_a_credit_unit_is_due_the_other_way_round(w):
    k = w.seed(kind="credit", right="put", long_k=716, short_k=717, entry=0.9, target=0.3, stop=0.95)
    w.mark(k, 0.2)
    out, _ = w.run("status")
    assert out["units"][0]["due"] == ["target"]
    w.mark(k, 0.97)
    out, _ = w.run("status")
    assert out["units"][0]["due"] == ["stop"]


def test_status_mark_writes_a_marks_note_and_shows_it(w):
    k = w.seed()
    out, code = w.run("status", "--mark")
    assert code == 0 and out["marks"]["written"] is True
    n = w.notes("marks")
    assert len(n) == 1 and n[0]["broker"] == BROKER and n[0]["units"][k]["basis"] == "quote"
    assert n[0]["units"][k]["value"] == pytest.approx(0.8)          # long mid 2.00 less short mid 1.20
    assert out["units"][0]["mark"] == "0.8" and out["units"][0]["mark_basis"] == "quote"


def test_status_without_mark_reads_no_quote(w):
    w.seed()
    w.quote_error = RuntimeError("must not be read")
    out, code = w.run("status")
    assert code == 0 and "marks" not in out and w.notes("marks") == []


def test_status_on_a_broken_ledger_fails_closed(w):
    w.ledger_path.write_text("not json\n")
    out, code = w.run("status")
    assert code == 1 and out["ok"] is False and out["entries_blocked"] is True


# ---- open: the happy paths ---------------------------------------------------------------------------------------------

def test_dry_open_sends_nothing_and_writes_a_dry_run_note(w):
    out, code = w.run("open", "--decision", w.decision(), "--dry")
    assert code == 0 and out["outcome"] == "dry_run" and out["sent"] is False
    assert out["qty"] == 1 and out["unit"] == SPY_KEY and Decimal(out["max_loss_usd"]) == 80
    assert w.client.submitted == [] and w.kinds() == ["note"]
    n = w.payloads("note")[0]
    assert n["msg"] == "dry_run" and n["broker"] == BROKER and n["client_order_id"] == out["client_order_id"]
    assert n["quotes"]["net"]["net_mid"] == "0.80" and n["decision"]["underlying"] == "SPY"
    assert w.state().orders_today == 0          # a dry run counts as no order


def test_open_writes_the_decision_first_then_the_order_then_sends_it(w):
    seen = []
    orig = w.client.submit_order
    w.client.submit_order = lambda order_data: (seen.append([r["kind"] for r in w.records()]), orig(order_data))[1]
    out, code = w.run("open", "--decision", w.decision())
    assert code == 0 and out["sent"] is True and out["outcome"] == "pending"
    assert seen == [["decision", "order"]]               # the decision, then the order, both on the ledger before the send
    dp = w.payloads("decision")[0]
    assert dp["broker"] == BROKER and dp["unit"] == SPY_KEY and dp["qty"] == 1 and dp["decision"]["kind"] == "debit"
    assert dp["quotes"]["long"]["open_interest"] == 1000
    op = w.payloads("order")[0]
    assert op["client_order_id"] == dp["client_order_id"] == out["client_order_id"]
    assert op["intent"] == "open" and op["unit"] == SPY_KEY and op["order_class"] == "mleg"
    assert (op["target_net"], op["stop_net"], op["exit_by"]) == (2.0, 0.4, "2027-01-14")
    assert op["max_loss_usd"] == pytest.approx(80.0) and op["limit_net"] == 0.8
    sub = w.client.submitted
    assert len(sub) == 1 and sub[0]["order_class"] == "mleg" and sub[0]["type"] == "limit" and \
        sub[0]["time_in_force"] == "day" and sub[0]["limit_price"] == 0.8 and sub[0]["qty"] == 1
    assert [g["position_intent"] for g in sub[0]["legs"]] == ["buy_to_open", "sell_to_open"]
    assert [g["symbol"] for g in sub[0]["legs"]] == [SPY_LONG, SPY_SHORT]
    assert out["client_order_id"].startswith("osp-2026-12-17-1-")


def test_an_order_that_fills_at_once_is_a_held_unit(w):
    w.client.fills = [("2.00", "1.20")]
    out, code = w.run("open", "--decision", w.decision())
    assert code == 0 and out["outcome"] == "filled" and out["filled_qty"] == 1
    assert Decimal(out["fill_net_price"]) == Decimal("0.8")
    s = w.state()
    assert [u.key for u in s.units] == [SPY_KEY] and s.cash == Decimal("1920") and s.orders_today == 1
    st, _ = w.run("status")
    assert st["units"][0]["unit"] == SPY_KEY and st["units"][0]["entry_net"] == "0.8" and st["pending"] == []


def test_an_order_that_fills_while_followed_is_booked(w):
    w.client.fill_on_lookup = ("2.00", "1.20")
    out, code = w.run("open", "--decision", w.decision())
    assert code == 0 and out["outcome"] == "filled" and w.state().units[0].qty == 1


def test_the_pending_order_holds_its_loss_against_free_cash(w):
    w.run("open", "--decision", w.decision())
    s = w.state()
    assert s.units == () and len(s.pending) == 1 and s.free_cash == Decimal("1920")
    out, _ = w.run("status")
    assert out["pending"][0]["unit"] == SPY_KEY and Decimal(out["pending"][0]["held_usd"]) == 80


def test_a_credit_spread_opens_with_its_width_held_back(w):
    w.set_quotes(PUT_LONG, "1.08", "1.12")
    w.set_quotes(PUT_SHORT, "1.98", "2.02")
    w.client.fills = [("1.10", "2.00")]
    out, code = w.run("open", "--decision", w.credit_decision())
    assert code == 0 and out["outcome"] == "filled" and out["qty"] == 10 and Decimal(out["max_loss_usd"]) == 100
    sub = w.client.submitted[0]
    assert sub["limit_price"] == -0.9                        # an open of a credit unit receives
    s = w.state()
    assert s.units[0].net_side == "credit" and s.cash == Decimal("2900")
    assert s.free_cash == Decimal("2900") - Decimal("100") * 10    # the width x 100 a contract is held back


def test_derisk_halves_the_rooms(w):
    w.clock.advance(days=-2)
    k = w.seed(qty=1, entry=4.0, long_k=600, short_k=610)
    w.clock.advance(days=1)
    w.mark(k, 0.6)                                              # equity 1660: 17% below the peak, yesterday
    w.clock.advance(days=1)
    s = w.state()
    assert s.derisk and not s.halt_latched
    w.pair(717, 722, "1.40", "1.20")
    d = w.decision(limit_net=0.2, target_net=1.0, stop_net=0.1)
    out, code = w.run("open", "--decision", d, "--dry")
    assert code == 0 and out["derisk"] is True and out["qty"] == 2          # 5% x 1660 x 0.5 = 41.5, at $20 a contract


# ---- open: every refusal is a ledger record, nothing is sent --------------------------------------------------------

def _stale(w):
    w.set_quotes(SPY_LONG, "1.98", "2.02", age=120)


def _wide(w):
    w.set_quotes(SPY_LONG, "1.50", "2.50")


def _moved(w):
    w.set_quotes(SPY_LONG, "2.98", "3.02")


def _oob(w):
    w.set_quotes(SPY_LONG, "0.98", "1.02")


def _halt(w):
    Ledger(w.ledger_path).append("note", {"msg": "safety_latch_set", "latch": "halt", "broker": BROKER})


def _day_stop(w):
    w.clock.advance(days=-1)
    k = w.seed(qty=5, entry=0.5, long_k=600, short_k=610)
    w.mark(k, 0.5)
    w.clock.advance(days=1)
    w.mark(k, 0.0)
    assert w.state().stop_today and not w.state().derisk


def _held(w):
    w.seed()


def _pending(w):
    w.seed(fills=False)


def _missing_quote(w):
    w.drop_quote(SPY_SHORT)


def _quote_error(w):
    w.quote_error = RuntimeError("feed down")


def _low_oi(w):
    w.oi = 100


def _oi_error(w):
    w.oi = RuntimeError("no contract")


def _market_closed(w):
    w.market_info = {"is_open": False, "market_day": True, "date": "2026-12-17"}


def _market_error(w):
    w.market_info = RuntimeError("clock down")


def _before_open(w):
    w.clock.t = datetime(2026, 12, 17, 14, 0, tzinfo=UTC)       # 09:00 New York


def _after_close(w):
    w.clock.t = datetime(2026, 12, 17, 20, 45, tzinfo=UTC)      # 15:45 New York


def _calendar_error(w):
    w.sessions_error = RuntimeError("calendar down")


def _blocked(w):
    p = w.tmp / "limits.yaml"
    d = yaml.safe_load(cli.LIMITS_PATH.read_text())
    d["blocked_symbols"] = ["SPY"]
    p.write_text(yaml.safe_dump(d))
    w.limits_path = p


def _corrupt(w):
    w.ledger_path.write_text("not json\n")


REFUSALS = [
    ("quote_stale", _stale, {}), ("leg_too_wide", _wide, {}), ("price_moved", _moved, {}),
    ("net_out_of_bounds", _oob, {}), ("quote_missing", _missing_quote, {}), ("quote_unavailable", _quote_error, {}),
    ("open_interest_low", _low_oi, {}), ("open_interest_unavailable", _oi_error, {}),
    ("market_closed", _market_closed, {}), ("market_closed", _market_error, {}),
    ("outside_session", _before_open, {}), ("outside_session", _after_close, {}),
    ("calendar_unavailable", _calendar_error, {}), ("latch", _halt, {}), ("latch", _day_stop, {}),
    ("already_held", _held, {}), ("already_held", _pending, {}), ("governor", _blocked, {}),
    ("zero_qty", None, {"limit_net": 4.5, "target_net": 4.8, "stop_net": 4.0}),
    ("exit_by_late", None, {"expiry": "2027-01-19", "exit_by": "2027-01-18"}),
    ("decision_invalid", None, {"extra": 1}), ("decision_invalid", None, {"kind": "credit"}),
]


@pytest.mark.parametrize("code_wanted,setup,over", REFUSALS, ids=[f"{c}-{i}" for i, (c, _s, _o) in enumerate(REFUSALS)])
def test_every_refusal_is_a_ledger_record_and_nothing_is_sent(w, code_wanted, setup, over):
    if setup:
        setup(w)
    over = dict(over)
    if over.get("expiry") == "2027-01-19":
        w.set_quotes(occ("SPY", date(2027, 1, 19), "call", 717), "1.98", "2.02")
        w.set_quotes(occ("SPY", date(2027, 1, 19), "call", 722), "1.18", "1.22")
    before = len(w.records("order"))
    out, code = w.run("open", "--decision", w.decision(**over))
    assert code == 1 and out["outcome"] == "refused" and out["sent"] is False
    assert code_wanted in out["codes"] and out["record_written"] is True
    ref = w.payloads("refusal")[-1]
    assert ref["source"] == "spread_order" and ref["broker"] == BROKER and ref["command"] == "open"
    assert code_wanted in ref["codes"] and ref["reasons"] and ref["dry"] is False
    assert w.client.submitted == [] and len(w.records("order")) == before and w.payloads("decision") == []


def test_a_decision_that_is_missing_or_not_json_is_refused_and_recorded(w):
    out, code = w.run("open", "--decision", str(w.tmp / "nope.json"))
    assert code == 1 and "decision_missing" in out["codes"] and w.payloads("refusal")[0]["decision"] is None
    bad = w.tmp / "bad.json"
    bad.write_text("{not json")
    out, code = w.run("open", "--decision", str(bad))
    assert code == 1 and "decision_invalid" in out["codes"] and w.payloads("refusal")[-1]["decision_text"] == "{not json"


def test_a_stock_underlying_must_pass_the_volume_and_price_floor(w):
    exp = date(2027, 1, 15)
    w.set_quotes(occ("XYZ", exp, "call", 717), "1.98", "2.02")
    w.set_quotes(occ("XYZ", exp, "call", 722), "1.18", "1.22")
    w.bars = [{"close": 100, "volume": 1000}] * 20
    out, code = w.run("open", "--decision", w.decision(underlying="XYZ"))
    assert code == 1 and "stock_volume_low" in out["codes"] and w.client.submitted == []
    w.bars = [{"close": 100, "volume": 10_000_000}] * 20
    out, code = w.run("open", "--decision", w.decision(underlying="XYZ"), "--dry")
    assert code == 0 and out["outcome"] == "dry_run"
    w.bars = RuntimeError("no bars")
    out, code = w.run("open", "--decision", w.decision(underlying="XYZ"))
    assert code == 1 and "bars_unavailable" in out["codes"]


def test_an_etf_needs_no_bars(w):
    w.bars = RuntimeError("must not be read")
    out, code = w.run("open", "--decision", w.decision(), "--dry")
    assert code == 0


def test_a_dry_run_that_would_be_refused_is_refused(w):
    _stale(w)
    out, code = w.run("open", "--decision", w.decision(), "--dry")
    assert code == 1 and out["dry"] is True and out["outcome"] == "refused" and w.payloads("refusal")[0]["dry"] is True


def test_the_governor_is_called_before_the_adapter_and_its_reasons_are_recorded(w, monkeypatch):
    calls = []
    real = cli.governor.check_spread
    monkeypatch.setattr(cli.governor, "check_spread",
                        lambda *a, **k: (calls.append(len(w.client.submitted)), real(*a, **k))[1])
    w.run("open", "--decision", w.decision())
    assert calls[0] == 0                                  # called before anything was sent
    _blocked(w)
    w.pair(700, 705, "2.00", "1.20")
    out, code = w.run("open", "--decision", w.decision(long_strike=700, short_strike=705))
    assert code == 1 and any("blocked" in m for m in out["reasons"])


def test_the_pots_numbers_reach_the_governor_in_memory(w):
    cfg, limits, err = cli._load_config(w.deps)
    assert err is None and limits["spread_max_loss_pct"] == 5 and limits["spread_open_risk_pct"] == 75
    assert limits["daily_loss_stop_pct"] == 10
    shared = yaml.safe_load(cli.LIMITS_PATH.read_text())
    assert "spread_max_loss_pct" not in shared and shared["daily_loss_stop_pct"] == 3     # the shared file is untouched


def test_a_ledger_that_cannot_be_read_is_a_refusal_with_no_order(w):
    _corrupt(w)
    out, code = w.run("open", "--decision", w.decision())
    assert code == 1 and "ledger_unreadable" in out["codes"] and out["record_written"] is False
    assert w.client.submitted == []


def test_a_config_that_cannot_be_read_is_a_refusal(w):
    w.deps.config_path = w.tmp / "missing.yaml"
    out, code = w.run("open", "--decision", w.decision())
    assert code == 1 and "config_unreadable" in out["codes"] and w.client.submitted == []


def test_the_stop_flag_refuses_an_open_after_the_decision_is_written(w):
    w.stop_path.write_text("stop")
    out, code = w.run("open", "--decision", w.decision())
    assert code == 1 and out["sent"] is False and "adapter_refused" in out["codes"]
    assert w.client.submitted == [] and w.kinds() == ["decision", "refusal"]


def test_a_send_that_raises_is_unknown_not_a_refusal_and_is_not_retried(w):
    w.client.boom = TimeoutError("slow")
    out, code = w.run("open", "--decision", w.decision())
    assert code == 1 and out["outcome"] == "pending" and out["outcome_unknown"] is True
    assert w.kinds()[:2] == ["decision", "order"] and w.client.submitted == [] and w.payloads("refusal") == []
    assert any(n.get("msg") == aa.UNKNOWN for n in w.payloads("note"))


def test_an_adapter_that_raises_leaves_a_note_and_says_unknown(w):
    class Broken:
        def submit_spread(self, *a, **k):
            raise RuntimeError("boom")

    w.deps.make_broker = lambda ledger, limits, cfg, stop_path: Broken()
    out, code = w.run("open", "--decision", w.decision())
    assert code == 1 and out["outcome"] == "unknown" and out["sent"] is None and "send_failed" in out["codes"]
    assert w.notes("send_failed")[0]["client_order_id"] == out["client_order_id"] and w.payloads("refusal") == []


def test_an_order_rejected_at_once_is_not_filled(w):
    orig = w.client.submit_order

    def rejecting(order_data):
        o = orig(order_data)
        o.status = NS(value="rejected")
        return o

    w.client.submit_order = rejecting
    out, code = w.run("open", "--decision", w.decision())
    assert code == 1 and out["sent"] is False and "adapter_refused" in out["codes"]


def test_the_order_counter_numbers_the_days_orders(w):
    w.client.fills = [("2.00", "1.20")]
    a, _ = w.run("open", "--decision", w.decision())
    w.pair(700, 705, "2.00", "1.20")
    w.client.fills = [("2.00", "1.20")]
    b, _ = w.run("open", "--decision", w.decision(long_strike=700, short_strike=705))
    assert a["client_order_id"].split("-")[4] == "1" and b["client_order_id"].split("-")[4] == "2"


def test_usage_errors_exit_2(w):
    out, code = w.run("open")
    assert code == 2 and "usage" in out["error"]
    out, code = w.run("nonsense")
    assert code == 2


# ---- the script's own hygiene ---------------------------------------------------------------------------------------------

def test_the_script_imports_no_other_pot_and_no_other_pot_imports_it():
    tree = ast.parse((ROOT / "scripts" / "spread_order.py").read_text())
    names = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names += [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            names.append(n.module or "")
    assert not [x for x in names if "cryptotrade" in x or "daytrade" in x]
    for other in ("crypto_order.py", "daytrade_order.py"):
        assert "spread_order" not in (ROOT / "scripts" / other).read_text()


def test_the_script_never_names_a_key_or_an_endpoint_variable():
    text = (ROOT / "scripts" / "spread_order.py").read_text()
    for name in ("ALPACA_API_KEY", "ALPACA_API_SECRET", "ALPACA_API_BASE_URL", "APCA_API"):
        assert name not in text
    assert "paper=True" in text and "live" not in text.lower().replace("deliver", "")


def test_no_limit_number_is_hard_coded_in_the_script():
    text = (ROOT / "scripts" / "spread_order.py").read_text()
    for needle in ("0.05", "75", "2000", "500000000", "spread_max_loss_pct *", "* 0.5"):
        assert needle not in text.replace("1500", "")


def test_the_shipped_config_and_limits_are_unchanged_by_a_session(w):
    before = (cli.LIMITS_PATH.read_bytes(), sconfig.CONFIG_PATH.read_bytes())
    w.run("open", "--decision", w.decision(), "--dry")
    w.run("status")
    assert (cli.LIMITS_PATH.read_bytes(), sconfig.CONFIG_PATH.read_bytes()) == before


# ======================================== chunk 43.9: close, cancel, refresh ========================================

def open_filled(w, credit=False):
    """Open a spread through the script and fill it at once; returns its key."""
    if credit:
        w.set_quotes(PUT_LONG, "1.08", "1.12")
        w.set_quotes(PUT_SHORT, "1.98", "2.02")
        w.client.fills = [("1.10", "2.00")]
        out, code = w.run("open", "--decision", w.credit_decision())
    else:
        w.client.fills = [("2.00", "1.20")]
        out, code = w.run("open", "--decision", w.decision())
    assert code == 0 and out["outcome"] == "filled"
    return out["unit"]


def test_close_sends_the_reverse_two_leg_order_for_the_held_unit_and_nothing_else(w):
    key = open_filled(w)
    w.client.fills = [("1.50", "0.50")]
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00", "--reason", "target reached")
    assert code == 0 and out["outcome"] == "filled" and out["qty"] == 1 and out["unit"] == key
    assert len(w.client.submitted) == 2
    sub = w.client.submitted[1]
    assert sub["order_class"] == "mleg" and sub["type"] == "limit" and sub["time_in_force"] == "day" and sub["qty"] == 1
    assert [g["position_intent"] for g in sub["legs"]] == ["sell_to_close", "buy_to_close"]
    assert [g["symbol"] for g in sub["legs"]] == [SPY_LONG, SPY_SHORT]
    assert sub["limit_price"] == -1.0                        # a close of a debit unit receives
    cp = w.payloads("order")[1]
    assert cp["intent"] == "close" and cp["unit"] == key and cp["net_side"] == "debit" and cp["limit_net"] == 1.0
    assert not {"target_net", "stop_net", "exit_by"} & set(cp)
    s = w.state()
    assert s.units == () and s.cash == Decimal("2020")      # 2000 - 80 + 100
    assert out["pot"]["cash"] == "2020.0"


def test_the_close_request_is_a_note_written_before_the_order(w):
    key = open_filled(w)
    seen = []
    orig = w.client.submit_order
    w.client.submit_order = lambda order_data: (
        seen.append([(r["kind"], r["payload"].get("msg")) for r in w.records()][-2:]), orig(order_data))[1]
    w.run("close", "--unit", key, "--limit-net", "1.00", "--reason", "target")
    assert seen == [[("note", "close_request"), ("order", None)]]    # the request, then the order, before the send
    n = w.notes("close_request")[0]
    assert n["unit"] == key and n["reason"] == "target" and n["limit_net"] == 1.0 and n["broker"] == BROKER


def test_a_credit_unit_is_closed_by_paying_to_buy_it_back(w):
    key = open_filled(w, credit=True)
    assert w.state().cash == Decimal("2900")
    w.client.fills = [("0.60", "1.10")]
    out, code = w.run("close", "--unit", key, "--limit-net", "0.50")
    assert code == 0 and out["outcome"] == "filled"
    sub = w.client.submitted[1]
    assert sub["limit_price"] == 0.5 and [g["position_intent"] for g in sub["legs"]] == ["sell_to_close", "buy_to_close"]
    s = w.state()
    assert s.units == () and s.cash == Decimal("2900") - Decimal("500")


def test_a_partial_close_leaves_the_rest_held(w):
    w.pair(717, 722, "1.20", "1.00")
    w.client.fills = [("1.20", "1.00")]
    d = w.decision(limit_net=0.2, target_net=1.0, stop_net=0.1)
    out, _ = w.run("open", "--decision", d)
    assert out["outcome"] == "filled" and out["qty"] == 5
    w.client.fills = [("1.50", "0.50")]
    out, code = w.run("close", "--unit", SPY_KEY, "--limit-net", "1.00", "--qty", "2")
    assert code == 0 and w.state().units[0].qty == 3


def test_close_dry_sends_nothing(w):
    key = open_filled(w)
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00", "--dry")
    assert code == 0 and out["outcome"] == "dry_run" and len(w.client.submitted) == 1
    assert w.notes("dry_run")[-1]["command"] == "close" and w.state().units[0].qty == 1


def test_close_refuses_a_unit_that_is_not_held(w):
    out, code = w.run("close", "--unit", "SPY|2027-01-15|call|1|2", "--limit-net", "1.00")
    assert code == 1 and "not_held" in out["codes"] and w.client.submitted == []
    assert w.payloads("refusal")[0]["command"] == "close" and w.payloads("refusal")[0]["unit"] == "SPY|2027-01-15|call|1|2"


@pytest.mark.parametrize("args,code_wanted", [
    (["--qty", "2"], "qty_invalid"), (["--qty", "0"], "qty_invalid"),
    (["--limit-net", "0"], "limit_invalid"), (["--limit-net", "5"], "limit_invalid"),
    (["--limit-net", "6"], "limit_invalid"), (["--limit-net", "1.005"], "limit_invalid"),
    (["--limit-net", "abc"], "limit_invalid"), (["--limit-net", "nan"], "limit_invalid")])
def test_close_refuses_a_bad_quantity_or_price(w, args, code_wanted):
    key = open_filled(w)
    base = {"--limit-net": "1.00"}
    for i in range(0, len(args), 2):
        base[args[i]] = args[i + 1]
    argv = ["close", "--unit", key] + [x for kv in base.items() for x in kv]
    out, code = w.run(*argv)
    assert code == 1 and code_wanted in out["codes"] and len(w.client.submitted) == 1
    assert w.payloads("refusal")[-1]["codes"] == out["codes"]


def test_close_needs_the_market_open_but_no_session_window_and_no_latch(w):
    key = open_filled(w)
    w.market_info = {"is_open": False, "market_day": True, "date": "2026-12-17"}
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00")
    assert code == 1 and "market_closed" in out["codes"]
    w.market_info = None
    w.clock.t = datetime(2026, 12, 17, 20, 45, tzinfo=UTC)         # 15:45 New York: after session_close
    _halt(w)                                                       # and the pot is halted
    assert w.state().halt_latched
    w.client.fills = [("1.50", "0.50")]
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00")
    assert code == 0 and out["outcome"] == "filled"


def test_close_is_not_blocked_by_the_stop_flag(w):
    key = open_filled(w)
    w.stop_path.write_text("stop")
    w.client.fills = [("1.50", "0.50")]
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00")
    assert code == 0 and out["outcome"] == "filled"


def test_a_second_close_while_one_is_open_is_refused(w):
    key = open_filled(w)
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00")
    assert code == 0 and out["outcome"] == "pending"
    out, code = w.run("close", "--unit", key, "--limit-net", "1.10")
    assert code == 1 and "close_pending" in out["codes"] and len(w.client.submitted) == 2


def test_close_says_refresh_when_the_ledger_and_the_account_disagree(w):
    key = w.seed()                                          # in the ledger, never at the account
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00")
    assert code == 1 and "refresh_needed" in out["codes"] and w.client.submitted == []
    assert out["reasons"][0].startswith("refresh_needed") and "refresh" in out["reasons"][0]
    assert w.payloads("refusal")[-1]["reconcile"]["differences"][0]["unit"] == key


def test_close_refuses_when_the_account_cannot_be_read(w):
    key = open_filled(w)
    w.client.get_orders = lambda filter=None: (_ for _ in ()).throw(RuntimeError("down"))
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00")
    assert code == 1 and "account_unreadable" in out["codes"] and len(w.client.submitted) == 1


def test_a_worthless_debit_unit_cannot_be_closed_and_the_script_says_why(w):
    key = open_filled(w)
    w.set_quotes(SPY_LONG, "0.00", "0.01")
    w.set_quotes(SPY_SHORT, "0.00", "0.02")
    out, code = w.run("close", "--unit", key, "--limit-net", "0.01")
    assert code == 1 and out["outcome"] == "refused" and "worthless_unit" in out["codes"]
    assert "governor needs a net price above 0" in out["reasons"][0] and len(w.client.submitted) == 1
    out, code = w.run("close", "--unit", key, "--limit-net", "0")
    assert code == 1 and {"worthless_unit", "limit_invalid"} <= set(out["codes"])
    assert w.state().units[0].qty == 1                      # nothing changed: the unit is still held


def test_a_worthless_unit_is_read_from_its_last_mark_when_no_quote_comes(w):
    key = open_filled(w)
    w.mark(key, 0.0)
    w.quote_error = RuntimeError("feed down")
    out, code = w.run("close", "--unit", key, "--limit-net", "0.01")
    assert code == 1 and "worthless_unit" in out["codes"]


def test_a_cheap_but_quoted_unit_can_still_be_closed(w):
    key = open_filled(w)
    w.set_quotes(SPY_LONG, "0.03", "0.06")
    w.set_quotes(SPY_SHORT, "0.01", "0.02")
    w.client.fills = [("0.03", "0.02")]
    out, code = w.run("close", "--unit", key, "--limit-net", "0.01")
    assert code == 0 and out["outcome"] == "filled"


def test_a_missing_quote_never_blocks_a_close(w):
    key = open_filled(w)
    w.quote_error = RuntimeError("feed down")
    w.client.fills = [("1.50", "0.50")]
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00")
    assert code == 0 and out["outcome"] == "filled"
    assert "error_type" in w.notes("close_request")[0]["quotes"]


def test_the_governor_is_called_before_a_close_is_sent(w, monkeypatch):
    key = open_filled(w)
    monkeypatch.setattr(cli.governor, "check_spread",
                        lambda *a, **k: cli.governor.Decision(False, ["test: refused"]))
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00")
    assert code == 1 and "governor" in out["codes"] and len(w.client.submitted) == 1


# ---- cancel ----------------------------------------------------------------------------------------------------------------

def test_cancel_cancels_one_unfilled_osp_order_by_client_order_id(w):
    out, _ = w.run("open", "--decision", w.decision())
    coid = out["client_order_id"]
    out, code = w.run("cancel", "--client-order-id", coid)
    assert code == 0 and out["outcome"] == "cancelled" and out["client_order_id"] == coid
    assert w.client.cancelled == ["o-1"]
    assert w.notes("order_final")[-1]["status"] == "canceled"
    s = w.state()
    assert s.pending == () and s.units == () and s.free_cash == Decimal("2000")     # the held loss is released


def test_cancel_by_the_brokers_order_id(w):
    w.run("open", "--decision", w.decision())
    out, code = w.run("cancel", "--order-id", "o-1")
    assert code == 0 and out["outcome"] == "cancelled" and w.client.cancelled == ["o-1"]


def test_cancel_refuses_a_filled_a_partly_filled_another_pots_and_an_unknown_order(w):
    d = w.decision(limit_net=0.3, target_net=1.0, stop_net=0.1)
    w.pair(717, 722, "1.50", "1.20")
    out, _ = w.run("open", "--decision", d)
    assert out["qty"] == 3
    w.client.fill("o-1", "1.50", "1.20", qty=1)
    out2, code = w.run("cancel", "--client-order-id", out["client_order_id"])
    assert code == 1 and "partly_filled" in out2["codes"] and w.client.cancelled == []
    _, code = w.run("cancel", "--client-order-id", "dt-2026-12-17-1-abcd1234")
    assert code == 1 and w.client.cancelled == []
    out3, code = w.run("cancel", "--client-order-id", "osp-2026-12-17-9-ffffffff")
    assert code == 1 and "not_open" in out3["codes"]
    out4, code = w.run("cancel", "--order-id", "nope")
    assert code == 1 and "not_open" in out4["codes"]
    assert [p["command"] for p in w.payloads("refusal") if p.get("source") == "spread_order"] == ["cancel"] * 4


def test_cancel_never_cancels_an_order_of_another_prefix_at_the_account(w):
    w.client.orders["x-1"] = NS(id="x-1", client_order_id="dt-9", status=NS(value="accepted"), filled_qty="0",
                                filled_avg_price=None, symbol="SPY", side=NS(value="buy"), group_id=None,
                                group_role=None, type=NS(value="limit"), qty="1", legs=None, limit_price="1",
                                stop_price=None)
    out, code = w.run("cancel", "--order-id", "x-1")
    assert code == 1 and "not_open" in out["codes"] and w.client.cancelled == []


def test_cancel_needs_exactly_one_selector(w):
    assert w.run("cancel")[1] == 2
    assert w.run("cancel", "--order-id", "a", "--client-order-id", "b")[1] == 2


def test_cancel_that_the_broker_refuses_is_reported(w):
    out, _ = w.run("open", "--decision", w.decision())
    w.client.cancel_order_by_id = lambda oid: (_ for _ in ()).throw(RuntimeError("no"))
    out, code = w.run("cancel", "--client-order-id", out["client_order_id"])
    assert code == 1 and out["outcome"] == "cancel_failed"


# ---- refresh ---------------------------------------------------------------------------------------------------------------

def test_refresh_records_the_fill_and_writes_the_marks(w):
    out, _ = w.run("open", "--decision", w.decision())
    assert out["outcome"] == "pending"
    w.client.fill("o-1", "2.00", "1.20")
    r, code = w.run("refresh")
    assert code == 0 and r["outcome"] == "refreshed" and r["fills"][0]["unit"] == SPY_KEY
    assert r["fills"][0]["qty"] == 1 and r["marks"]["written"] is True and r["reconcile"]["agree"] is True
    s = w.state()
    assert s.units[0].qty == 1 and s.units[0].last_mark == Decimal("0.8") and s.units[0].mark_basis == "quote"
    assert w.notes("marks")[0]["units"][SPY_KEY]["long_mid"] == pytest.approx(2.0)
    assert r["pot"]["units"][0]["mark"] == "0.8"
    r2, code = w.run("refresh")                              # nothing new: no new fill
    assert code == 0 and r2["fills"] == []


def test_refresh_marks_a_held_unit_between_zero_and_the_width(w):
    open_filled(w)
    w.set_quotes(SPY_LONG, "99.98", "100.02")
    w.set_quotes(SPY_SHORT, "0.98", "1.02")
    w.leg_mids[SPY_LONG] = (Decimal("99.98"), Decimal("100.02"), 2)
    r, code = w.run("refresh")
    assert code == 0 and w.notes("marks")[-1]["units"][SPY_KEY]["value"] == 5.0           # the width
    w.set_quotes(SPY_LONG, "0.98", "1.02")
    w.set_quotes(SPY_SHORT, "2.98", "3.02")
    w.run("refresh")
    assert w.notes("marks")[-1]["units"][SPY_KEY]["value"] == 0.0


def test_a_leg_with_no_fresh_quote_keeps_the_last_mark_and_flags_the_equity_stale(w):
    open_filled(w)
    w.run("refresh")                                         # a first mark of 0.80
    w.set_quotes(SPY_LONG, "2.98", "3.02", age=300)          # too old
    r, code = w.run("refresh")
    assert code == 0
    m = w.notes("marks")[-1]["units"][SPY_KEY]
    assert m["basis"] == "stale" and m["value"] == pytest.approx(0.8)
    s = w.state()
    assert s.equity_basis == "stale" and s.units[0].last_mark == Decimal("0.8") and s.warnings


def test_a_unit_with_no_quote_and_no_mark_is_left_unmarked_not_booked_as_zero(w):
    open_filled(w)
    w.quote_error = RuntimeError("feed down")
    r, code = w.run("refresh")
    assert code == 0 and r["marks"]["written"] is False and r["marks"]["unmarked"] == [SPY_KEY]
    assert r["marks"]["quotes_error"] == "RuntimeError" and w.notes("marks") == []
    assert w.state().units[0].mark_basis == "entry"


def test_refresh_with_nothing_held_writes_no_marks(w):
    r, code = w.run("refresh")
    assert code == 0 and r["marks"] == {"written": False, "reason": "no_units"} and w.notes("marks") == []


def test_refresh_ends_an_expired_order_and_releases_what_it_held(w):
    w.run("open", "--decision", w.decision())
    assert w.state().pending
    w.client.orders["o-1"].status = NS(value="expired")
    r, code = w.run("refresh")
    assert code == 0 and w.notes("order_final")[-1]["status"] == "expired"
    assert w.state().pending == () and w.state().free_cash == Decimal("2000")


def test_refresh_shouts_when_the_ledger_and_the_account_disagree(w):
    open_filled(w)
    ghost = NS(id="g-1", client_order_id="osp-2026-12-17-7-deadbeef", status=NS(value="filled"), filled_qty="2",
               filled_avg_price=None, symbol=None, side=None, group_id=None, group_role=None, type=NS(value="limit"),
               qty="2", limit_price="1", stop_price=None, legs=[
                   NS(id="g-1-0", symbol=occ("SPY", date(2027, 1, 15), "call", 700), side=NS(value="buy"),
                      position_intent=NS(value="buy_to_open"), filled_qty="2", filled_avg_price="2.0",
                      status=NS(value="filled"), client_order_id=None, group_id=None, group_role=None, legs=None,
                      qty="2", type=NS(value="limit"), limit_price=None, stop_price=None),
                   NS(id="g-1-1", symbol=occ("SPY", date(2027, 1, 15), "call", 705), side=NS(value="sell"),
                      position_intent=NS(value="sell_to_open"), filled_qty="2", filled_avg_price="1.0",
                      status=NS(value="filled"), client_order_id=None, group_id=None, group_role=None, legs=None,
                      qty="2", type=NS(value="limit"), limit_price=None, stop_price=None)])
    w.client.orders["g-1"] = ghost
    r, code = w.run("refresh")
    assert code == 1 and r["reconcile"]["agree"] is False and "DISAGREE" in r["loud"]
    assert r["reconcile"]["differences"][0] == {"unit": "SPY|2027-01-15|call|700|705", "ledger": 0, "account": 2}


def test_refresh_warns_when_a_spread_orders_legs_cannot_be_recorded(w):
    w.run("open", "--decision", w.decision())
    o = w.client.orders["o-1"]
    o.legs[0].filled_qty, o.legs[0].filled_avg_price = "1", "2.0"       # one leg filled, the other not
    o.filled_qty = "1"
    r, code = w.run("refresh")
    assert code == 1 and r["warnings"] and "LEGS CANNOT BE RECORDED" in r["loud"]
    assert w.payloads("fill") == []


def test_refresh_reads_units_held_for_weeks(w):
    open_filled(w)
    w.clock.advance(days=20)
    w.set_quotes(SPY_LONG, "2.98", "3.02")
    r, code = w.run("refresh")
    assert code == 0 and r["reconcile"]["agree"] is True and w.notes("marks")[-1]["units"][SPY_KEY]["value"] == \
        pytest.approx(1.8)


def test_refresh_survives_a_broker_that_cannot_be_built(w):
    def boom(*a):
        raise RuntimeError("no keys")

    w.deps.make_broker = boom
    r, code = w.run("refresh")
    assert code == 1 and r["outcome"] == "failed" and r["error_type"] == "RuntimeError"


def test_refresh_writes_a_halt_latch_note_when_the_pot_has_tripped_one(w):
    k = w.seed(qty=2, entry=9.0, long_k=600, short_k=610)
    w.mark(k, 4.0)                                           # equity 1000: half the peak
    assert w.state().halt_latched and w.state().latch_notes()
    w.run("refresh")
    assert any(n.get("msg") == "safety_latch_set" and n["latch"] == "halt" for n in w.payloads("note"))
    assert w.state().latch_notes() == []


def test_the_script_never_sends_a_single_leg_order_or_cancel_stale():
    text = (ROOT / "scripts" / "spread_order.py").read_text()
    assert "cancel_stale(" not in text and "submit(" not in text and "submit_bracket" not in text
    assert text.count("submit_spread(") == 1


# ======================================== chunk 43.14: shadow units (A14) ========================================

LIMIT_ONLY = {"latch", "zero_qty"}
ZERO_QTY = {"limit_net": 4.5, "target_net": 4.8, "stop_net": 4.0}


def shadows(w):
    return w.notes("shadow_open")


def test_a_decision_refused_only_for_the_halt_latch_is_kept_as_a_shadow_unit(w):
    _halt(w)
    out, code = w.run("open", "--decision", w.decision())
    assert code == 1 and out["outcome"] == "refused" and out["sent"] is False and out["codes"] == ["latch"]
    assert [r["kind"] for r in w.records()][-2:] == ["refusal", "note"]            # the refusal, then the shadow unit
    (sh,) = shadows(w)
    assert out["shadow"]["written"] is True and out["shadow"]["shadow_id"] == sh["shadow_id"]
    assert sh["broker"] == BROKER and sh["unit"] == SPY_KEY and sh["refused_for"] == ["latch"] and sh["reasons"]
    assert sh["net_side"] == "debit" and sh["entry_net"] == 0.8 and sh["limit_net"] == 0.8
    assert sh["price_basis"] == "limit" and sh["max_loss_per_contract"] == pytest.approx(80)
    assert sh["qty"] == 1 and sh["exit_by"] == "2027-01-14" and sh["decision"]["limit_net"] == 0.8
    assert sh["long_symbol"] == SPY_LONG and sh["short_symbol"] == SPY_SHORT and sh["width"] == 5
    assert sh["quotes"]["net"]["net_mid"] and sh["pot"]["halt_latched"] is True
    assert "client_order_id" not in sh


def test_a_decision_refused_only_for_the_day_stop_is_kept_as_a_shadow_unit(w):
    _day_stop(w)
    out, code = w.run("open", "--decision", w.decision())
    assert code == 1 and out["codes"] == ["latch"] and out["shadow"]["written"] is True
    (sh,) = shadows(w)
    assert sh["refused_for"] == ["latch"] and sh["pot"]["stop_today"] is True


def test_a_decision_refused_only_because_no_contract_fits_the_rooms_is_a_shadow_unit_of_zero_contracts(w):
    out, code = w.run("open", "--decision", w.decision(**ZERO_QTY))
    assert code == 1 and out["codes"] == ["zero_qty"] and out["shadow"]["written"] is True
    (sh,) = shadows(w)
    assert sh["refused_for"] == ["zero_qty"] and sh["qty"] == 0 and sh["entry_net"] == 4.5
    assert sh["max_loss_per_contract"] == pytest.approx(450)


def test_a_governor_refusal_of_a_limit_alone_is_a_shadow_unit_and_any_other_is_not(w, monkeypatch):
    from engine.governor import Decision
    monkeypatch.setattr(cli.governor, "check_spread", lambda *a, **k: Decision(
        False, ["spread: open spread risk with this unit exceeds spread_open_risk_pct of equity"]))
    out, code = w.run("open", "--decision", w.decision())
    assert code == 1 and out["codes"] == ["governor"] and out["shadow"]["written"] is True
    assert shadows(w)[0]["refused_for"] == ["governor"]
    monkeypatch.setattr(cli.governor, "check_spread", lambda *a, **k: Decision(
        False, ["spread: open spread risk with this unit exceeds spread_open_risk_pct of equity",
                "max_orders_per_day reached"]))
    out, code = w.run("open", "--decision", w.decision("again.json", underlying="SPY", long_strike=700,
                                                       short_strike=705))
    assert code == 1 and "shadow" not in out
    assert len(shadows(w)) == 1 and w.client.submitted == []


@pytest.mark.parametrize("code_wanted,setup,over", [x for x in REFUSALS if x[0] not in LIMIT_ONLY],
                         ids=lambda x: x if isinstance(x, str) else "")
def test_a_refusal_for_anything_but_a_limit_is_kept_as_no_shadow_unit(w, code_wanted, setup, over):
    if setup:
        setup(w)
    over = dict(over)
    if over.get("expiry") == "2027-01-19":
        w.set_quotes(occ("SPY", date(2027, 1, 19), "call", 717), "1.98", "2.02")
        w.set_quotes(occ("SPY", date(2027, 1, 19), "call", 722), "1.18", "1.22")
    out, code = w.run("open", "--decision", w.decision(**over))
    assert code == 1 and code_wanted in out["codes"] and "shadow" not in out
    assert shadows(w) == []


@pytest.mark.parametrize("setup", [_stale, _wide, _moved, _oob, _missing_quote, _low_oi, _market_closed, _before_open,
                                   _calendar_error])
def test_a_latch_with_a_floor_or_window_failure_beside_it_is_no_shadow_unit(w, setup):
    setup(w)
    _halt(w)
    out, code = w.run("open", "--decision", w.decision())
    assert code == 1 and "latch" in out["codes"] and len(out["codes"]) > 1 and "shadow" not in out
    assert shadows(w) == []


def test_a_latch_with_a_held_unit_beside_it_is_no_shadow_unit(w):
    w.seed()
    _halt(w)
    out, code = w.run("open", "--decision", w.decision())
    assert code == 1 and "already_held" in out["codes"] and shadows(w) == []


def test_a_dry_run_keeps_no_shadow_unit(w):
    _halt(w)
    out, code = w.run("open", "--decision", w.decision(), "--dry")
    assert code == 1 and out["codes"] == ["latch"] and out["shadow"] == {"written": False, "reason": "dry"}
    assert shadows(w) == [] and w.payloads("refusal")[-1]["dry"] is True


def test_the_same_unit_is_not_shadowed_twice_while_the_first_is_open(w):
    _halt(w)
    w.run("open", "--decision", w.decision())
    out, code = w.run("open", "--decision", w.decision("two.json"))
    assert code == 1 and out["shadow"] == {"written": False, "reason": "already_shadowed", "unit": SPY_KEY}
    assert len(shadows(w)) == 1 and len(w.payloads("refusal")) == 2


def test_a_shadow_unit_sends_no_order_and_makes_no_order_fill_or_decision_record(w):
    _halt(w)
    w.run("open", "--decision", w.decision())
    w.run("open", "--decision", w.decision("b.json", long_strike=700, short_strike=705, limit_net=4.5,
                                           target_net=4.8, stop_net=4.0))
    w.run("refresh")
    w.run("status", "--mark")
    assert w.client.submitted == [] and w.client.orders == {}
    assert {r["kind"] for r in w.records()} <= {"refusal", "note"}
    assert w.payloads("decision") == [] and w.payloads("order") == [] and w.payloads("fill") == []
    assert w.state().units == () and w.state().pending == () and w.state().orders_today == 0


def test_the_pot_reads_nothing_of_a_shadow_unit_for_any_real_figure(w):
    key = w.seed(qty=1, entry=0.8)
    w.mark(key, 0.9)
    base = list(Ledger(w.ledger_path))
    _halt(w)
    w.pair(700, 705, "2.90", "1.20")
    w.run("open", "--decision", w.decision("b.json", long_strike=700, short_strike=705, limit_net=1.5,
                                           target_net=3.0, stop_net=1.0, exit_by="2027-01-14"))
    w.run("refresh")
    assert shadows(w) and any(m.get("shadow") for m in w.notes("marks"))
    full = [r for r in Ledger(w.ledger_path) if not (r["kind"] == "note" and r["payload"].get("latch"))]
    bare = []
    for r in full:
        p = r["payload"]
        if r["kind"] == "note" and p.get("msg") == "shadow_open":
            continue
        if r["kind"] == "note" and p.get("msg") == "marks":
            p = {**p, "shadow": {}}
        if r["kind"] == "refusal":
            continue
        bare.append({**r, "payload": p})
    with_shadow = spot.compute(full, CFG, w.clock.t)
    without = spot.compute(bare, CFG, w.clock.t)
    for f in ("cash", "free_cash", "equity", "equity_basis", "day_start_equity", "loss_today", "stop_today", "peak",
              "drawdown_pct", "derisk", "open_spread_risk_usd", "units", "pending"):
        assert getattr(with_shadow, f) == getattr(without, f), f
    assert with_shadow.governor_state()["spreads"] == {key: 1}
    assert len(base) < len(full)


def test_refresh_marks_an_open_shadow_unit_beside_the_real_ones_from_the_same_quotes(w):
    _halt(w)
    w.run("open", "--decision", w.decision())
    r, code = w.run("refresh")
    assert code == 0 and r["marks"]["written"] is True and r["marks"]["units"] == {}
    (m,) = w.notes("marks")
    assert m["units"] == {} and set(m["shadow"]) == {SPY_KEY}
    e = m["shadow"][SPY_KEY]
    assert e["value"] == pytest.approx(0.8) and e["basis"] == "quote" and "ended" not in e
    assert e["long_mid"] == pytest.approx(2.0) and e["short_mid"] == pytest.approx(1.2)
    w.set_quotes(SPY_LONG, "2.98", "3.02")
    w.run("status", "--mark")                                     # status --mark marks them too
    assert w.notes("marks")[-1]["shadow"][SPY_KEY]["value"] == pytest.approx(1.8)


def test_a_real_unit_and_a_shadow_unit_are_marked_in_the_same_note_in_their_own_parts(w):
    key = w.seed(qty=1, entry=0.8)
    _halt(w)
    w.pair(700, 705, "2.90", "1.20")
    w.run("open", "--decision", w.decision("b.json", long_strike=700, short_strike=705, limit_net=1.5,
                                           target_net=3.0, stop_net=1.0))
    other = "SPY|2027-01-15|call|700|705"
    w.run("status", "--mark")
    m = w.notes("marks")[-1]
    assert set(m["units"]) == {key} and set(m["shadow"]) == {other}
    assert m["shadow"][other]["value"] == pytest.approx(1.7)
    assert w.state().units[0].last_mark == Decimal("0.8")


def test_a_shadow_unit_with_no_fresh_quote_keeps_its_last_mark_flagged_stale(w):
    _halt(w)
    w.run("open", "--decision", w.decision())
    w.run("refresh")
    w.set_quotes(SPY_LONG, "2.98", "3.02", age=300)
    w.run("refresh")
    e = w.notes("marks")[-1]["shadow"][SPY_KEY]
    assert e["basis"] == "stale" and e["value"] == pytest.approx(0.8)


def test_a_shadow_unit_with_no_quote_and_no_mark_is_left_unmarked(w):
    _halt(w)
    w.run("open", "--decision", w.decision())
    w.quote_error = RuntimeError("feed down")
    r, code = w.run("refresh")
    assert code == 0 and r["marks"]["written"] is False and r["marks"]["shadow_unmarked"] == [SPY_KEY]
    assert w.notes("marks") == []


def test_a_shadow_unit_ends_by_the_exit_date_rule_of_a_real_unit(w):
    _halt(w)
    w.run("open", "--decision", w.decision())                    # exit_by 2027-01-14
    w.clock.t = datetime(2027, 1, 13, 20, 30, tzinfo=UTC)         # the day before: 15:30 New York
    w.run("refresh")
    assert "ended" not in w.notes("marks")[-1]["shadow"][SPY_KEY]
    w.clock.t = datetime(2027, 1, 14, 19, 0, tzinfo=UTC)          # exit day, 14:00 New York: before guard_from
    w.run("refresh")
    assert "ended" not in w.notes("marks")[-1]["shadow"][SPY_KEY]
    w.clock.t = datetime(2027, 1, 14, 20, 20, tzinfo=UTC)         # 15:20 New York: from guard_from
    w.set_quotes(SPY_LONG, "2.48", "2.52")
    w.run("refresh")
    e = w.notes("marks")[-1]["shadow"][SPY_KEY]
    assert e["ended"] is True and e["ended_reason"] == "exit_by" and e["value"] == pytest.approx(1.3)
    n = len(w.notes("marks"))
    w.clock.t = datetime(2027, 1, 14, 20, 40, tzinfo=UTC)
    r, _ = w.run("refresh")                                       # an ended shadow unit is not marked again
    assert r["marks"] == {"written": False, "reason": "no_units"} and len(w.notes("marks")) == n


def test_a_shadow_unit_whose_exit_day_was_missed_ends_on_the_next_marks(w):
    _halt(w)
    w.run("open", "--decision", w.decision())
    w.clock.t = datetime(2027, 1, 15, 15, 0, tzinfo=UTC)
    w.run("refresh")
    e = w.notes("marks")[-1]["shadow"][SPY_KEY]
    assert e["ended"] is True and e["ended_reason"] == "exit_by"


def test_an_ended_shadow_unit_is_no_longer_open_and_the_same_unit_can_be_shadowed_again():
    def rec(msg, **kw):
        return {"kind": "note", "payload": {"msg": msg, **kw}}

    recs = [rec("shadow_open", unit="K"), rec("marks", units={}, shadow={"K": {"value": 1.0}}),
            rec("marks", units={}, shadow={"K": {"value": 1.1, "ended": True}})]
    assert cli._open_shadows(recs)[0] == {}
    recs.append(rec("shadow_open", unit="K"))
    open_, last = cli._open_shadows(recs)
    assert set(open_) == {"K"} and "K" not in last           # a new life starts with no mark


def test_the_shadow_code_changes_no_limit_and_names_no_key():
    text = (ROOT / "scripts" / "spread_order.py").read_text()
    assert "shadow_open" in text and "submit_spread(" in text and text.count("submit_spread(") == 1


# ---- spec 42, chunk 42.?osp-hold: hold add -------------------------------------------------------------------------------

def hold_args(w, unit=SPY_KEY, reason="Above the 20-day average and under target; the stop and exit_by stand."):
    t = (w.clock.t - timedelta(minutes=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return ["hold", "add", "--unit", unit, "--reason", reason, "--input", "bars", "SPY 1Day", t,
            "--input", "quote", "SPY leg quotes", t]


def hold_refused(res, w, *codes):
    out, code = res
    assert code == 1 and out["outcome"] == "refused" and out["written"] is False and out["sent"] is False
    for c in codes:
        assert c in out["codes"], (c, out["codes"], out["reasons"])
    assert out["record_written"] is False and "refusal" not in w.kinds()
    assert w.client.submitted == [] and w.client.cancelled == []


def test_hold_add_writes_one_note_and_nothing_else(w):
    key = w.seed(qty=2)
    before = len(w.records())
    out, code = w.run(*hold_args(w, key))
    assert code == 0 and out["outcome"] == "recorded" and out["written"] is True and out["sent"] is False
    assert (out["unit"], out["qty_held"], out["holds_today"]) == (key, 2, 1)
    new = w.records()[before:]
    assert [r["kind"] for r in new] == ["note"]
    p = new[0]["payload"]
    assert p["msg"] == "agent_hold" and p["source"] == "spread_order" and p["broker"] == BROKER
    assert (p["unit"], p["qty_held"]) == (key, 2) and p["reason"].startswith("Above") and p["at"] == out["at"]
    assert [i["kind"] for i in p["inputs"]] == ["bars", "quote"]
    assert Ledger(w.ledger_path).verify() and w.client.submitted == []


def test_a_hold_note_changes_nothing_the_pot_reads(w):
    key = w.seed(qty=2)
    a = w.state()
    w.run(*hold_args(w, key))
    b = w.state()
    assert (a.cash, a.equity, a.units, a.orders_today) == (b.cash, b.equity, b.units, b.orders_today)


def test_a_hold_for_a_unit_the_pot_does_not_hold_is_refused_and_writes_nothing(w):
    w.seed()
    n = len(w.records())
    hold_refused(w.run(*hold_args(w, "SPY|2027-01-15|call|700|705")), w, "not_held")
    assert len(w.records()) == n


def test_a_hold_on_an_empty_or_broken_ledger_is_refused_and_writes_nothing(w):
    hold_refused(w.run(*hold_args(w)), w, "not_held")
    assert not w.ledger_path.exists()
    key = w.seed()
    lines = w.ledger_path.read_text(encoding="utf-8").splitlines()
    lines[0] = lines[0].replace("SPY", "SPX")
    w.ledger_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    before = w.ledger_path.read_bytes()
    hold_refused(w.run(*hold_args(w, key)), w, "ledger_unreadable")
    assert w.ledger_path.read_bytes() == before


def test_a_second_hold_inside_the_gap_is_refused_and_one_after_it_is_written(w):
    key = w.seed()
    assert w.run(*hold_args(w, key))[1] == 0
    w.clock.advance(minutes=CFG.hold_gap_minutes - 1)
    n = len(w.records())
    hold_refused(w.run(*hold_args(w, key)), w, "hold_gap")
    assert len(w.records()) == n
    w.clock.advance(minutes=2)
    out, code = w.run(*hold_args(w, key))
    assert code == 0 and out["holds_today"] == 2 and len(w.notes("agent_hold")) == 2


def test_the_cap_refuses_the_next_note_and_the_gap_is_per_unit(w, tmp_path):
    a = w.seed(long_k=717, short_k=722)
    b = w.seed(long_k=700, short_k=705)
    import yaml
    raw = yaml.safe_load((ROOT / "config" / "options_spread.yaml").read_text(encoding="utf-8"))
    raw.update(hold_notes_per_session=2, hold_gap_minutes=1)
    p = tmp_path / "osp.yaml"
    p.write_text(yaml.safe_dump(raw), encoding="utf-8")
    w.deps.config_path = p
    assert w.run(*hold_args(w, a))[1] == 0
    assert w.run(*hold_args(w, b))[1] == 0                  # another unit: no gap between them
    w.clock.advance(minutes=5)
    n = len(w.records())
    hold_refused(w.run(*hold_args(w, a)), w, "hold_cap")
    assert len(w.records()) == n


def test_from_guard_from_on_a_hold_is_refused(w):
    key = w.seed()
    w.clock.t = datetime(2026, 12, 17, 20, 15, tzinfo=UTC)         # 15:15 New York
    hold_refused(w.run(*hold_args(w, key)), w, "guard_hold")


def test_a_closed_market_refuses_a_hold(w):
    key = w.seed()
    w.market_info = {"is_open": False, "market_day": True, "date": "2026-12-17"}
    hold_refused(w.run(*hold_args(w, key)), w, "market_closed")
    w.market_info = RuntimeError("down")
    hold_refused(w.run(*hold_args(w, key)), w, "market_closed")


def test_a_bad_reason_or_input_is_refused(w):
    key = w.seed()
    hold_refused(w.run(*hold_args(w, key, reason="  ")), w, "decision_invalid")
    hold_refused(w.run("hold", "add", "--unit", key, "--reason", "keep"), w, "decision_invalid")
    hold_refused(w.run("hold", "add", "--unit", key, "--reason", "keep", "--input", "tea", "x",
                       "2026-12-17T15:00:00Z"), w, "decision_invalid")


def test_a_hold_builds_no_broker_and_an_unreadable_config_refuses(w, tmp_path):
    key = w.seed()
    w.deps.make_broker = lambda *a, **k: (_ for _ in ()).throw(AssertionError("a hold builds no broker"))
    assert w.run(*hold_args(w, key))[1] == 0
    w.deps.config_path = tmp_path / "missing.yaml"
    hold_refused(w.run(*hold_args(w, key)), w, "config_unreadable")


def test_the_hold_keys_are_in_the_config_and_must_be_positive_whole_numbers(tmp_path):
    import yaml
    assert (CFG.hold_gap_minutes, CFG.hold_notes_per_session) == (30, 12)
    raw = yaml.safe_load((ROOT / "config" / "options_spread.yaml").read_text(encoding="utf-8"))
    for k, v in (("hold_gap_minutes", 0), ("hold_notes_per_session", 2.5), ("hold_gap_minutes", True)):
        r = dict(raw)
        r[k] = v
        p = tmp_path / "c.yaml"
        p.write_text(yaml.safe_dump(r), encoding="utf-8")
        with pytest.raises(sconfig.SpreadConfigError):
            sconfig.load(p)


def test_a_close_after_a_hold_sends_the_same_request_as_without_one(w, tmp_path, clock):
    key = open_filled(w)
    w.client.fills = [("1.50", "0.50")]
    assert w.run(*hold_args(w, key))[1] == 0
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00", "--reason", "target reached")
    with_hold = w.client.submitted[1]
    w2 = World(tmp_path / "b", clock) if (tmp_path / "b").mkdir() is None else None
    key2 = open_filled(w2)
    w2.client.fills = [("1.50", "0.50")]
    out2, code2 = w2.run("close", "--unit", key2, "--limit-net", "1.00", "--reason", "target reached")
    assert code == code2 == 0 and out["outcome"] == out2["outcome"] == "filled"
    strip = lambda o: {k: v for k, v in o.items() if k != "client_order_id"}
    assert strip(with_hold) == strip(w2.client.submitted[1])
    from tests.ledger_fields import drop_added_fields
    base = [r["kind"] for r in w2.records()]
    assert [r["kind"] for r in drop_added_fields(w.records())] == base
