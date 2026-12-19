"""Spec 35, chunk 35.5 (A6, A7, A8): one script is the only way a day-trading order is sent, and it refuses outside
the limits. Fake clients only: no network, no keys, nothing is ever sent to Alpaca. The real adapter runs on a fake
client and writes a real ledger; the clock, the market clock and the quote are injected.
"""
import ast
import io
import json
import re
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import alpaca_adapter as aa  # noqa: E402
from engine import governor, ledger as ledger_mod, safety  # noqa: E402
from engine.daytrade import config as dtconfig  # noqa: E402
from engine.daytrade import decision as dec  # noqa: E402
from engine.daytrade import pot  # noqa: E402
import daytrade_order as cli  # noqa: E402

UTC = timezone.utc
import dataclasses as _dc
CFG = _dc.replace(dtconfig.load(), max_trades_per_day=3)  # the tests assume a cap of 3 (the live config has none, ADR-0052)
LIMITS = governor.load_limits(ROOT / "config" / "limits.yaml")
ENV = {"APCA_API_KEY_ID": "dummy-id-for-tests", "APCA_API_SECRET_KEY": "dummy-secret-for-tests"}
NOW = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)          # Thursday 10:00 New York (winter time), inside the window
COID = re.compile(r"^dt-2026-12-10-\d+-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


# ---- a frozen clock for the ledger's own timestamps, the injected world, a fake Alpaca client ------------------------

class Clock:
    def __init__(self, t):
        self.t = t

    def advance(self, seconds):
        self.t += timedelta(seconds=seconds)

    def at(self, hh, mm=0, day=(2026, 12, 10)):
        """Set the clock to a New York wall-clock time (winter: UTC-5)."""
        self.t = datetime(*day, hh + 5, mm, tzinfo=UTC)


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
    """Stands in for alpaca's TradingClient: records what would have been sent, answers lookups from `orders`."""

    def __init__(self):
        self.submitted, self.orders, self.all_orders, self.cancelled = [], {}, [], []

    def get_account(self):
        raise AssertionError("the pot's state is judged, never the account's")

    def get_all_positions(self):
        raise AssertionError("the pot's state is judged, never the account's")

    def submit_order(self, order_data):
        self.submitted.append(order_data)
        return NS(id="o-1", status=NS(value="accepted"), filled_qty="0", filled_avg_price=None)

    def get_order_by_client_id(self, coid):
        return self.orders[coid]

    def get_orders(self, filter=None):
        return list(self.all_orders) if filter is not None else []

    def cancel_order_by_id(self, oid):
        self.cancelled.append(oid)


def open_clock(close="16:00"):
    return {"is_open": True, "market_day": True, "date": "2026-12-10", "open": "09:30", "close": close,
            "early_close": close != "16:00", "now_ny": "2026-12-10T10:00:00-05:00"}


def good_quote(bid=19.99, ask=20.00, **kw):
    q = {"symbol": "AAA", "bid": bid, "ask": ask, "bid_size": 1, "ask_size": 1, "quote_age_seconds": 2.0,
         "stale": False, "crossed": False, "feed": "iex", "quote_time": "2026-12-10T09:59:58-05:00"}
    q.update(kw)
    return q


class World:
    def __init__(self, tmp_path, clock):
        self.tmp, self.clock = tmp_path, clock
        self.ledger_path = tmp_path / "dt-ledger.jsonl"
        self.client = Client()
        self.clock_answer = open_clock()
        self.quote_answer = good_quote()
        self.built = 0
        self.seeded_orders = 0
        self.stop_path = tmp_path / "NOSTOP"
        self.broker_boom = None
        self.deps = cli.Deps(now=lambda: self.clock.t, clock=self._clock, quote=self._quote,
                             make_broker=self._broker, stop_path=self.stop_path)
        import yaml as _y
        _c = _y.safe_load((ROOT / "config" / "daytrade.yaml").read_text(encoding="utf-8"))
        _c["max_trades_per_day"] = 3
        (self.tmp / "daytrade_cap3.yaml").write_text(_y.safe_dump(_c), encoding="utf-8")
        self.deps.config_path = self.tmp / "daytrade_cap3.yaml"

    def _clock(self):
        if isinstance(self.clock_answer, Exception):
            raise self.clock_answer
        return self.clock_answer

    def _quote(self, symbol):
        if isinstance(self.quote_answer, Exception):
            raise self.quote_answer
        return self.quote_answer

    def _broker(self, ledger, limits, cfg, stop_path):
        self.built += 1
        if self.broker_boom:
            raise self.broker_boom
        br = aa.AlpacaPaperBroker(ledger, limits, cfg.pot_usd, paper=True, client=self.client, env=ENV,
                                  stop_path=stop_path, broker_name=cfg.broker)
        br._bracket_builder = lambda b, c: ("BRACKET", aa.bracket_request_fields(b, c))
        br._filter_builder = lambda **k: NS(**k)
        br._nested_builder = lambda: None
        return br

    def decision(self, name="decision.json", **over):
        d = {"symbol": "AAA", "entry": 20.00, "stop": 19.50, "target": 21.00,
             "reason": "Broke the opening range on 3x volume after an 8-K; stop under the range low.",
             "inputs": [{"kind": "bars", "ref": "AAA 5Min",
                         "time": (self.clock.t - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")},
                        {"kind": "news", "ref": "alpaca-news-123",
                         "time": (self.clock.t - timedelta(minutes=40)).strftime("%Y-%m-%dT%H:%M:%SZ")}],
             "written_at": (self.clock.t - timedelta(seconds=30)).strftime("%Y-%m-%dT%H:%M:%SZ")}
        d.update(over)
        for k in [k for k, v in d.items() if v is dec_missing]:
            del d[k]
        p = self.tmp / name
        p.write_text(json.dumps(d), encoding="utf-8")
        return p

    def run(self, *args, tick=10):
        self.clock.advance(tick)
        buf = io.StringIO()
        code = cli.main(["--ledger", str(self.ledger_path), *args], env=dict(ENV), out=buf, deps=self.deps)
        return code, json.loads(buf.getvalue())

    def buy(self, path=None, *extra, **over):
        return self.run("buy", "--decision", str(path or self.decision(**over)), *extra)

    def records(self):
        return [r for r in ledger_mod.Ledger(self.ledger_path)] if self.ledger_path.exists() else []

    def kinds(self):
        return [r["kind"] for r in self.records()]

    def append(self, kind, payload, at=None):
        if at:
            self.clock.t = at
        return ledger_mod.Ledger(self.ledger_path).append(kind, payload)

    def pot(self):
        return pot.from_ledger(str(self.ledger_path), CFG, self.clock.t)


dec_missing = object()


@pytest.fixture
def world(tmp_path, clock):
    return World(tmp_path, clock)


def ts(day, hh, mm=0):
    return datetime(*day, hh + 5, mm, tzinfo=UTC)


def seed_trade(w, coid, sym="AAA", qty=20, px=20.0, stop=19.5, target=21.0, exit_leg=None, exit_px=None,
               at=ts((2026, 12, 10), 9, 40)):
    """An order, its entry fill and optionally an exit fill, in the adapter's own record shapes."""
    o = {"symbol": sym, "side": "buy", "qty": qty, "est_price": px, "order_type": "market",
         "asset_class": "us_equity", "signal_date": None}
    w.seeded_orders += 1
    w.append("order", {"order": o, "broker": CFG.broker, "client_order_id": coid, "sent_as": "bracket",
                       "stop_price": stop, "target_price": target}, at=at)
    w.append("fill", {"symbol": sym, "side": "buy", "qty": qty, "price": px, "order_id": "o-" + coid,
                      "client_order_id": coid, "status": "filled", "broker": CFG.broker})
    if exit_leg:
        w.append("fill", {"symbol": sym, "side": "sell", "qty": qty, "price": exit_px, "order_id": "x-" + coid,
                          "client_order_id": coid, "status": "filled", "leg": exit_leg, "broker": CFG.broker})


def refused(code, out, w, *codes, record=True):
    """The refusal contract: exit 1, nothing sent, no order record, a refusal record, the reasons printed."""
    assert code == 1 and out["outcome"] == "refused" and out["sent"] is False
    for c in codes:
        assert c in out["codes"], (c, out["codes"], out["reasons"])
    assert len(out["reasons"]) >= len(codes) >= 1
    assert w.client.submitted == []
    if record:
        assert w.kinds().count("order") == w.seeded_orders        # no order record of its own
        assert out["record_written"] is True
        last = [r for r in w.records() if r["kind"] == "refusal"][-1]["payload"]
        assert last["broker"] == CFG.broker and last["reasons"] == out["reasons"] and last["source"] == "daytrade_order"
        return last


# ---- engine.daytrade.decision ----------------------------------------------------------------------------------------

def good(**over):
    d = {"symbol": "AAA", "entry": 20.0, "stop": 19.5, "target": 21.0, "reason": "a reason",
         "inputs": [{"kind": "bars", "ref": "AAA 5Min", "time": "2026-12-10T14:55:00Z"}],
         "written_at": "2026-12-10T14:59:30Z"}
    d.update(over)
    return d


def bad(obj, needle):
    with pytest.raises(dec.DecisionError) as e:
        dec.parse(obj, NOW)
    assert any(needle in p for p in e.value.problems), e.value.problems
    return e.value


def test_a_good_decision_parses_and_keeps_its_words():
    d = dec.parse(good(), NOW)
    assert (d.symbol, d.entry, d.stop, d.target) == ("AAA", Decimal("20.00"), Decimal("19.50"), Decimal("21.00"))
    assert d.reason == "a reason" and d.written_at == datetime(2026, 12, 10, 14, 59, 30, tzinfo=UTC)
    assert d.record() == good() and d.record() is not d.record()


@pytest.mark.parametrize("over,needle", [
    ({"symbol": "aaa"}, "symbol"), ({"symbol": "TOOLONG"}, "symbol"), ({"symbol": ""}, "symbol"),
    ({"symbol": 5}, "symbol"), ({"symbol": "A.B"}, "symbol"),
    ({"entry": "20.00"}, "entry"), ({"entry": True}, "entry"), ({"entry": float("nan")}, "entry"),
    ({"entry": 0}, "entry"), ({"entry": -1}, "entry"), ({"entry": 20.005}, "whole cents"),
    ({"stop": 19.123}, "whole cents"), ({"target": 21.001}, "whole cents"), ({"entry": None}, "entry"),
    ({"stop": 20.0}, "levels"), ({"stop": 20.5}, "levels"), ({"target": 20.0}, "levels"), ({"target": 19.0}, "levels"),
    ({"reason": ""}, "reason"), ({"reason": "   \n"}, "reason"), ({"reason": 5}, "reason"),
    ({"reason": "x" * (dec.REASON_MAX_CHARS + 1)}, "reason"), ({"reason": "bell\x07"}, "reason"),
    ({"inputs": []}, "inputs"), ({"inputs": "bars"}, "inputs"), ({"inputs": [{"kind": "bars"}]}, "inputs"),
    ({"inputs": [{"kind": "tea leaves", "ref": "x", "time": "2026-12-10T14:55:00Z"}]}, "kind"),
    ({"inputs": [{"kind": "bars", "ref": "", "time": "2026-12-10T14:55:00Z"}]}, "ref"),
    ({"inputs": [{"kind": "bars", "ref": "x", "time": "yesterday"}]}, "time"),
    ({"inputs": [{"kind": "bars", "ref": "x", "time": "2026-12-10T14:55:00"}]}, "time"),
    ({"inputs": [{"kind": "bars", "ref": "x", "time": "2026-12-10T15:30:00Z"}]}, "future"),
    ({"inputs": [{"kind": "bars", "ref": "x", "time": "2026-12-10T14:55:00Z", "extra": 1}]}, "inputs"),
    ({"inputs": [{"kind": "bars", "ref": "x", "time": "2026-12-10T14:55:00Z"}] * (dec.MAX_INPUTS + 1)}, "inputs"),
    ({"written_at": "2026-12-10T14:50:00Z"}, "old"), ({"written_at": "2026-12-10T15:10:00Z"}, "future"),
    ({"written_at": "2026-12-10T14:59:30"}, "written_at"), ({"written_at": 1760000000}, "written_at"),
    ({"written_at": None}, "written_at"), ({"written_at": "soon"}, "written_at"),
])
def test_a_decision_with_a_bad_field_is_refused_and_says_which(over, needle):
    bad(good(**over), needle)


def test_a_decision_with_a_missing_or_extra_key_is_refused():
    for k in dec.KEYS:
        d = good()
        del d[k]
        bad(d, k)
    bad(good(note="and also"), "note")
    bad([1, 2], "object")
    bad("text", "object")


def test_several_problems_are_all_reported():
    e = bad(good(symbol="x", reason=""), "symbol")
    assert len(e.problems) >= 2


def test_the_freshness_window_is_small_and_accepts_an_offset():
    assert dec.MAX_AGE_SECONDS <= 600
    dec.parse(good(written_at="2026-12-10T09:59:30-05:00"), NOW)
    dec.parse(good(written_at=(NOW - timedelta(seconds=dec.MAX_AGE_SECONDS)).strftime("%Y-%m-%dT%H:%M:%SZ")), NOW)
    bad(good(written_at=(NOW - timedelta(seconds=dec.MAX_AGE_SECONDS + 1)).strftime("%Y-%m-%dT%H:%M:%SZ")), "old")
    dec.parse(good(written_at=(NOW + timedelta(seconds=dec.FUTURE_SKEW_SECONDS)).strftime("%Y-%m-%dT%H:%M:%SZ")), NOW)


def test_loads_is_strict_about_duplicate_keys_and_non_finite_numbers():
    for text in ('{"a": 1, "a": 2}', '{"entry": NaN}', '{"entry": Infinity}', "not json", ""):
        with pytest.raises(dec.DecisionError):
            dec.loads(text)
    assert dec.loads('{"a": 1}') == {"a": 1}


def test_load_reads_a_file_and_names_a_missing_one(tmp_path):
    p = tmp_path / "d.json"
    p.write_text(json.dumps(good()), encoding="utf-8")
    assert dec.load(p, NOW).symbol == "AAA"
    with pytest.raises(dec.DecisionMissing):
        dec.load(tmp_path / "nope.json", NOW)
    p.write_text("x" * (dec.MAX_FILE_BYTES + 1), encoding="utf-8")
    with pytest.raises(dec.DecisionError):
        dec.load(p, NOW)


# ---- sizing (A7) -----------------------------------------------------------------------------------------------------

def size(entry, stop, equity=2000.0, cash=2000.0, **kw):
    s = pot.PotState  # noqa: F841  (the sizer takes plain numbers; the script passes the pot's)
    args = dict(entry=Decimal(str(entry)), stop=Decimal(str(stop)), ask=None, equity=equity, cash=cash,
                effective_risk_usd=10.0, effective_max_position_usd=500.0, held_qty=0, derisk=False,
                cfg=CFG, limits=LIMITS)
    args.update(kw)
    return dec.size_order(**args)


def test_a7_a_20_dollar_entry_with_a_19_50_stop_on_2000_dollars_is_20_shares():
    s = size(20.00, 19.50)
    assert s.qty == 20 and s.reasons == [] and s.risk_usd == Decimal("10.00") and s.notional == Decimal("400.00")


def test_a7_a_19_80_stop_is_25_shares_the_500_dollar_cap():
    s = size(20.00, 19.80)
    assert s.qty == 25 and s.cap_qty == 25 and s.risk_qty == 50


def test_sizing_uses_the_smaller_of_the_pots_risk_and_the_percent_of_its_equity():
    assert size(20.00, 19.50, equity=1990.0).qty == 19        # 0.5% of 1,990 is 9.95: 19 shares at 0.50
    assert size(20.00, 19.50, equity=2010.0).qty == 20        # the pot's own $10 stays the ceiling
    assert size(20.00, 19.50, effective_risk_usd=5.0).qty == 10     # de-risked: $5


def test_the_governor_position_cap_of_a_pot_a_little_under_2000_is_respected():
    s = size(20.00, 19.80, equity=1999.50)                   # 25% of 1,999.50 is 499.875: 24 shares, not 25
    assert s.qty == 24
    st = {"equity": 1999.5, "cash": 1999.5, "positions": {}, "cumulative_loss_usd": 0.5, "today_loss_usd": 0.0,
          "orders_today": 0}
    order = {"symbol": "AAA", "asset_class": "us_equity", "side": "buy", "qty": 24, "est_price": 20.0,
             "order_type": "market", "stop_price": 19.8}
    assert governor.check(order, st, LIMITS).allowed


def test_the_exact_boundary_is_not_lost_to_float_noise():
    # 100 shares at 3.00 with a 2.90 stop is exactly $10.00 of risk on a $10.00 limit. In floats the governor reads
    # 100 * (3.00 - 2.90) as 10.000000000000009 and refuses it (plan 29's footgun governor-float-risk). The sizer
    # mirrors the governor's own arithmetic and gives the size it will accept, one share less, and never a refusal.
    st = {"equity": 2000.0, "cash": 2000.0, "positions": {}, "cumulative_loss_usd": 0.0, "today_loss_usd": 0.0,
          "orders_today": 0}
    order = {"symbol": "AAA", "asset_class": "us_equity", "side": "buy", "qty": 100, "est_price": 3.0,
             "order_type": "market", "stop_price": 2.9}
    assert not governor.check(order, st, LIMITS).allowed             # the noise is real
    s = size(3.00, 2.90)
    assert s.qty == 99 and s.risk_qty == 100 and s.float_backoff == 1
    assert governor.check(dict(order, qty=s.qty), st, LIMITS).allowed
    # and where floats are exact, the exact size goes through
    assert size(20.00, 19.50).qty == 20 and size(20.00, 19.50).float_backoff == 0


@pytest.mark.parametrize("entry", [3.00, 7.37, 12.10, 19.99, 20.30, 33.33, 41.17, 55.55, 98.76])
def test_a_sized_order_is_never_refused_by_the_governor_for_its_size(entry):
    for dist in (0.05, 0.10, 0.17, 0.25, 0.30, 0.50, 1.00):
        stop = float(Decimal(str(entry)) - Decimal(str(dist)))
        if stop <= 0:
            continue
        s = size(entry, stop)
        if s.qty == 0:
            continue
        st = {"equity": 2000.0, "cash": 2000.0, "positions": {}, "cumulative_loss_usd": 0.0,
              "today_loss_usd": 0.0, "orders_today": 0}
        order = {"symbol": "AAA", "asset_class": "us_equity", "side": "buy", "qty": s.qty, "est_price": entry,
                 "order_type": "market", "stop_price": stop}
        d = governor.check(order, st, LIMITS)
        assert d.allowed, (entry, stop, s.qty, d.reasons)


def test_an_ask_above_the_entry_sizes_from_the_ask():
    s = size(20.00, 19.50, ask=Decimal("20.04"))
    assert s.qty == 18 and s.basis == Decimal("20.04")          # risk 0.54 a share: floor(10 / 0.54)
    assert size(20.00, 19.50, ask=Decimal("19.90")).qty == 20      # an ask under the entry changes nothing


def test_zero_shares_and_the_reasons_for_it():
    s = size(20.00, 9.00)
    assert s.qty == 0 and s.reasons == ["zero_qty"]
    s = size(600.00, 599.00)
    assert s.qty == 0 and s.reasons == ["position_cap"]
    s = size(25.00, 24.50, cash=20.0)
    assert s.qty == 0 and "cash_short" in s.reasons
    s = size(20.00, 19.50, held_qty=25)                         # 25 shares held already is the whole $500
    assert s.qty == 0 and s.reasons == ["position_cap"]
    assert size(20.00, 19.50, held_qty=10).qty == 15            # room for 15 more under the cap


def test_cash_limits_the_size_but_only_no_cash_at_all_refuses():
    s = size(20.00, 19.50, cash=100.0)
    assert s.qty == 5 and s.reasons == []


def test_derisk_halves_the_position_cap_and_the_risk():
    s = size(20.00, 19.80, effective_risk_usd=5.0, effective_max_position_usd=250.0, derisk=True)
    assert s.qty == 12 and s.cap_qty == 12 and s.risk_qty == 25


# ---- buy: a good order is sent (A7, A8) --------------------------------------------------------------------------------

def test_a_good_buy_is_sized_recorded_and_sent_as_one_bracket(world):
    code, out = world.buy()
    assert code == 0 and out["outcome"] == "pending" and out["sent"] is True and out["dry"] is False
    assert out["qty"] == 20 and out["stop"] == 19.5 and out["target"] == 21.0 and out["entry"] == 20.0
    assert COID.match(out["client_order_id"]) and out["client_order_id"].startswith("dt-2026-12-10-1-")
    assert len(world.client.submitted) == 1
    tag, f = world.client.submitted[0]
    assert tag == "BRACKET" and f["qty"] == 20 and f["client_order_id"] == out["client_order_id"]
    assert f["stop_loss"] == {"stop_price": 19.5} and f["take_profit"] == {"limit_price": 21.0}
    assert world.kinds() == ["decision", "order", "note"]
    d, o, _n = world.records()
    assert d["payload"]["client_order_id"] == o["payload"]["client_order_id"] == out["client_order_id"]
    assert d["payload"]["broker"] == o["payload"]["broker"] == "alpaca_paper_dt"
    assert d["payload"]["decision"]["symbol"] == "AAA" and d["payload"]["decision"]["reason"].startswith("Broke")
    assert d["seq"] < o["seq"]                                   # A8: the decision first
    assert d["payload"]["qty"] == 20
    s = world.pot()
    assert s.trades_today == 1 and s.trades_remaining == 2


def test_a7_through_the_script_a_19_80_stop_is_50_shares(world):
    # A7 read 25 shares under the $500 cap; with half the pot (ADR-0053) the risk line binds: $10 / $0.20 = 50
    code, out = world.buy(stop=19.80)
    assert code == 0 and out["qty"] == 50


def test_the_n_in_the_client_order_id_counts_the_days_trades(world):
    _c, a = world.buy()
    _c, b = world.buy()
    assert a["client_order_id"].split("-")[4] == "1" and b["client_order_id"].split("-")[4] == "2"
    assert a["client_order_id"] != b["client_order_id"]


def test_a8_the_decision_record_is_in_the_ledger_before_the_order_record(world, monkeypatch):
    seen = []
    orig = world.client.submit_order

    def spy(order_data):
        seen.append([r["kind"] for r in world.records()])
        return orig(order_data)
    world.client.submit_order = spy
    world.buy()
    assert seen == [["decision", "order"]]                       # both on disk before Alpaca was asked


def test_a8_a_failure_to_write_the_decision_stops_the_order(world, monkeypatch):
    orig = ledger_mod.Ledger.append

    def boom(self, kind, payload):
        if kind == "decision":
            raise OSError("disk full")
        return orig(self, kind, payload)
    monkeypatch.setattr(ledger_mod.Ledger, "append", boom)
    code, out = world.buy()
    refused(code, out, world, "ledger_write_failed")
    assert "decision" not in world.kinds() and world.built <= 1


def test_a_failure_to_write_anything_is_still_a_refusal_that_sends_nothing(world, monkeypatch):
    def boom(self, kind, payload):
        raise OSError("read-only")
    monkeypatch.setattr(ledger_mod.Ledger, "append", boom)
    code, out = world.buy()
    assert code == 1 and out["outcome"] == "refused" and out["record_written"] is False
    assert world.client.submitted == [] and "ledger_write_failed" in out["codes"]


# ---- buy: the refusals (A6), one test each --------------------------------------------------------------------------------

def test_refuses_when_the_decision_record_is_missing(world):
    code, out = world.run("buy", "--decision", str(world.tmp / "nope.json"))
    last = refused(code, out, world, "decision_missing")
    assert last["decision"] is None


def test_refuses_when_the_decision_record_is_not_json(world):
    p = world.tmp / "d.json"
    p.write_text("{not json", encoding="utf-8")
    code, out = world.buy(p)
    last = refused(code, out, world, "decision_invalid")
    assert last["decision"] is None and "{not json" in last["decision_text"]


def test_refuses_when_the_decision_record_is_invalid_and_keeps_it_in_the_refusal(world):
    code, out = world.buy(reason="")
    last = refused(code, out, world, "decision_invalid")
    assert last["decision"]["symbol"] == "AAA" and last["decision"]["reason"] == ""


def test_refuses_a_stale_decision_record(world):
    code, out = world.buy(written_at="2026-12-10T14:30:00Z")
    refused(code, out, world, "decision_invalid")
    assert "old" in " ".join(out["reasons"])


@pytest.mark.parametrize("answer", [{"is_open": False, "market_day": True}, {"market_day": False, "is_open": False}])
def test_refuses_when_the_market_is_closed(world, answer):
    world.clock_answer = dict(open_clock(), **answer)
    code, out = world.buy()
    refused(code, out, world, "market_closed")


def test_refuses_when_the_market_clock_cannot_be_read(world):
    world.clock_answer = RuntimeError("key=SECRET-VALUE")
    code, out = world.buy()
    refused(code, out, world, "market_closed")
    assert "SECRET-VALUE" not in json.dumps(out) and "SECRET-VALUE" not in json.dumps(world.records())
    assert "RuntimeError" in " ".join(out["reasons"])


def test_refuses_a_clock_answer_for_another_day(world):
    world.clock_answer = dict(open_clock(), date="2026-12-09")
    code, out = world.buy()
    refused(code, out, world, "market_closed")


@pytest.mark.parametrize("hh,mm", [(9, 30), (9, 34), (15, 20), (15, 21), (15, 55)])
def test_refuses_outside_the_entry_window(world, hh, mm):
    world.clock.at(hh, mm)
    code, out = world.buy()
    refused(code, out, world, "outside_entry_window")


@pytest.mark.parametrize("hh,mm", [(9, 35), (9, 36), (12, 0), (15, 19)])
def test_accepts_inside_the_entry_window(world, hh, mm):
    world.clock.at(hh, mm)
    code, out = world.buy()
    assert code == 0 and out["sent"] is True


def test_an_early_close_day_ends_the_window_at_12_20(world):
    world.clock_answer = open_clock(close="13:00")
    world.clock.at(12, 19)
    assert world.buy()[0] == 0
    world.client.submitted.clear()
    world.seeded_orders = 1                                       # the one sent above
    world.clock.at(12, 20)
    code, out = world.buy()
    refused(code, out, world, "outside_entry_window")


def test_refuses_a_close_it_does_not_know(world):
    world.clock_answer = open_clock(close="14:30")
    code, out = world.buy()
    refused(code, out, world, "market_closed")


def test_refuses_the_fourth_trade_of_the_day(world):
    for i in range(3):
        seed_trade(world, f"dt-2026-12-10-{i + 1}-x", qty=1, px=10.0, stop=9.5, target=11.0,
                   exit_leg="take_profit", exit_px=10.5)
    world.clock.t = NOW
    s = world.pot()
    assert s.trades_today == 3 and s.trades_remaining == 0
    code, out = world.buy()
    refused(code, out, world, "max_trades")


def test_trades_of_an_earlier_day_do_not_count(world):
    for i in range(3):
        seed_trade(world, f"dt-2026-12-09-{i + 1}-x", qty=1, px=10.0, stop=9.5, target=11.0, exit_leg="take_profit",
                   exit_px=10.5, at=ts((2026, 12, 9), 10, i))
    world.clock.t = NOW
    assert world.buy()[0] == 0


@pytest.mark.parametrize("over", [{"stop": 20.00}, {"stop": 20.50}, {"stop": 25.00}])
def test_refuses_a_stop_at_or_above_the_entry(world, over):
    code, out = world.buy(**over)
    refused(code, out, world, "bad_levels")


@pytest.mark.parametrize("over", [{"target": 20.00}, {"target": 19.00}])
def test_refuses_a_target_at_or_below_the_entry(world, over):
    code, out = world.buy(**over)
    refused(code, out, world, "bad_levels")


def test_refuses_when_the_sized_quantity_is_zero(world):
    world.quote_answer = good_quote(bid=9.5, ask=20.0)
    code, out = world.buy(stop=9.00, target=30.0)                # $11 a share at risk, $10 allowed
    refused(code, out, world, "zero_qty")


def test_zero_qty_refusal_says_what_would_fit(world):
    # A?dt-size-fresh. Record 14 of 2026-12-11: risk $9.87 against a $9.91 stop distance on a $158.16 entry.
    # One share fits when the stop sits no further than the risk below the basis, or the basis is no higher
    # than stop plus the risk. Both figures are rounded the safe way (stop up, entry down).
    assert cli._fit_one_share(Decimal("158.16"), Decimal("148.25"), Decimal("9.87")) == (Decimal("148.29"),
                                                                                        Decimal("158.12"))
    assert size(158.16, 148.25, effective_risk_usd=9.87, equity=1000.0).risk_qty == 0
    for lo, hi in [(Decimal("148.29"), Decimal("158.12"))]:
        assert size(158.16, lo, effective_risk_usd=9.87).risk_qty == 1       # the stop it names fits
        assert size(hi, 148.25, effective_risk_usd=9.87).risk_qty == 1       # the entry it names fits
    world.quote_answer = good_quote(bid=9.5, ask=20.0)
    code, out = world.buy(stop=9.00, target=30.0)                # $11 a share at risk, $10 allowed
    last = refused(code, out, world, "zero_qty")
    text = " ".join(out["reasons"])
    assert "stop distance of at most $10.00" in text and "stop of $10.00 or higher" in text, text
    assert "entry of at most $19.00" in text, text
    assert last["reasons"] == out["reasons"]


def test_refuses_when_the_position_would_pass_half_the_pot(world):
    # ADR-0053: the day-trading pot's cap is half the pot ($1,000 at its starting size), not limits.yaml's 25%
    world.quote_answer = good_quote(bid=1199.9, ask=1200.0)
    code, out = world.buy(entry=1200.0, stop=1199.0, target=1240.0)
    refused(code, out, world, "position_cap")
    seed_trade(world, "dt-2026-12-10-1-x", sym="BBB", qty=49, px=20.0, stop=19.9, target=22.0)   # $980 held
    world.quote_answer = good_quote(bid=19.99, ask=20.0)
    code, out = world.buy(symbol="BBB")
    refused(code, out, world, "position_cap")                    # the pot is under 2,000: half of it is 49 shares in all


def test_a_share_price_between_a_quarter_and_half_the_pot_now_fits(world):
    world.quote_answer = good_quote(bid=599.9, ask=600.0)        # refused under the old 25% line
    code, out = world.buy(entry=600.0, stop=599.0, target=620.0)
    assert code == 0 and out["qty"] == 1


def test_limits_yaml_is_not_edited_and_only_the_position_line_is_the_pots_own():
    from engine import governor as gov
    base = gov.load_limits(dtconfig.LIMITS_PATH)
    _cfg, lim, err = cli._load_config(cli.Deps(config_path=dtconfig.CONFIG_PATH, limits_path=dtconfig.LIMITS_PATH))
    assert err is None and base["max_position_pct"] == 25 and lim["max_position_pct"] == 50
    assert {k: v for k, v in lim.items() if k != "max_position_pct"} == {k: v for k, v in base.items() if k != "max_position_pct"}


def test_a_held_position_in_the_symbol_leaves_only_the_rest_of_the_cap(world):
    seed_trade(world, "dt-2026-12-10-1-x", sym="BBB", qty=20, px=20.0, stop=19.9, target=22.0)   # $400 held
    code, out = world.buy(symbol="BBB", stop=19.80)
    assert code == 0 and out["qty"] == 29         # the pot is at 1,998: half of it is 999.00, 49 shares in all (ADR-0053)


def test_refuses_when_the_pots_cash_is_short(world):
    seed_trade(world, "dt-2026-12-10-1-x", sym="BBB", qty=99, px=20.0, stop=19.95, target=22.0)  # cash left: $20
    world.quote_answer = good_quote(bid=24.99, ask=25.0)
    code, out = world.buy(entry=25.0, stop=24.5, target=26.0)
    refused(code, out, world, "cash_short")


def test_refuses_when_the_halt_latch_is_set_by_a_note(world):
    world.append("note", {"msg": safety.LATCH_SET_NOTE, "latch": safety.HALT, "broker": CFG.broker})
    code, out = world.buy()
    refused(code, out, world, "latch")
    assert "halt" in " ".join(out["reasons"])
    assert world.kinds().count("note") == 1                      # the standing note is not written again


def test_refuses_and_writes_the_latch_note_when_the_drawdown_trips_the_halt(world):
    seed_trade(world, "dt-2026-12-08-1-x", qty=100, px=20.0, stop=19.0, target=21.0, exit_leg="stop_loss",
               exit_px=4.0, at=ts((2026, 12, 8), 10, 0))        # -$1,600: 80% below the peak
    world.clock.t = NOW
    code, out = world.buy()
    refused(code, out, world, "latch")
    notes = [r["payload"] for r in world.records() if r["kind"] == "note"]
    assert [n["msg"] for n in notes] == [safety.LATCH_SET_NOTE] and notes[0]["latch"] == safety.HALT
    assert world.pot().halt_note_standing


def test_refuses_when_the_daily_loss_stop_is_on(world):
    seed_trade(world, "dt-2026-12-10-1-x", qty=100, px=20.0, stop=19.0, target=21.0, exit_leg="stop_loss",
               exit_px=19.0)                                     # -$100 today, 5% of the pot: over the 3% stop
    world.clock.t = NOW
    assert world.pot().daily_loss_stop
    code, out = world.buy()
    refused(code, out, world, "latch")
    assert "daily_loss_stop" in " ".join(out["reasons"])


def test_refuses_when_the_governor_refuses(world, monkeypatch):
    monkeypatch.setattr(governor, "ALWAYS_BLOCKED", frozenset({"ZZZT"}))   # empty since ADR-0061; ZZZT is made up
    world.quote_answer = good_quote(bid=19.99, ask=20.0)
    code, out = world.buy(symbol="ZZZT")
    refused(code, out, world, "governor")
    assert "ZZZT" in " ".join(out["reasons"]) or "blocked" in " ".join(out["reasons"])


def test_the_governor_judges_the_pot_not_the_account(world):
    code, out = world.buy()
    assert code == 0                                             # the fake client raises if the account is read


def test_an_adapter_refusal_is_reported_and_leaves_the_decision_behind(world):
    world.stop_path.write_text("stop", encoding="utf-8")         # the STOP flag
    code, out = world.buy()
    assert code == 1 and out["outcome"] == "refused" and out["sent"] is False
    assert "adapter_refused" in out["codes"] and world.client.submitted == []
    assert world.kinds() == ["decision", "refusal"]              # the decision was written; the adapter refused
    assert world.pot().trades_today == 0                          # a refused order is no trade


# ---- the quote check ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("q,code_", [
    (dict(stale=True, quote_age_seconds=300.0), "quote_stale"),
    (dict(crossed=True, bid=20.1, ask=20.0), "quote_crossed"),
    (dict(ask=20.06), "price_moved"),                            # more than 10% of the 0.50 risk above the entry
    (dict(bid=20.5, ask=21.0), "price_moved"),                   # the ask is at the target
    (dict(bid=21.5, ask=21.6), "price_moved"),
    (dict(bid=19.4, ask=19.45), "price_moved"),                  # the bid is at or below the stop
    (dict(bid=19.5, ask=19.6), "price_moved"),
    (dict(bid=None, ask=20.0), "quote_unavailable"),
    (dict(bid=0, ask=20.0), "quote_unavailable"),
    (dict(bid=19.9, ask=float("nan")), "quote_unavailable"),
])
def test_refuses_a_bad_quote(world, q, code_):
    world.quote_answer = good_quote(**q)
    code, out = world.buy()
    refused(code, out, world, code_)


def test_refuses_when_the_quote_cannot_be_fetched(world):
    world.quote_answer = ConnectionError("https://paper-api.example/?key=SECRET-VALUE")
    code, out = world.buy()
    refused(code, out, world, "quote_unavailable")
    assert "SECRET-VALUE" not in json.dumps(out) and "ConnectionError" in " ".join(out["reasons"])


def test_a_small_rise_in_the_ask_is_taken_and_the_size_follows_it(world):
    world.quote_answer = good_quote(bid=20.03, ask=20.04)
    code, out = world.buy()
    assert code == 0 and out["qty"] == 18 and out["entry"] == 20.0 and out["basis"] == 20.04


# ---- dry run ------------------------------------------------------------------------------------------------------------

def test_a_dry_run_does_everything_but_call_the_adapter(world):
    world.deps.make_broker = lambda *a: pytest.fail("a dry run must not build the broker")
    code, out = world.buy(None, "--dry")
    assert code == 0 and out["outcome"] == "dry_run" and out["sent"] is False and out["dry"] is True
    assert out["qty"] == 20 and COID.match(out["client_order_id"])
    assert world.kinds() == ["note"]
    n = world.records()[0]["payload"]
    assert n["msg"] == "dry_run" and n["decision"]["symbol"] == "AAA" and n["qty"] == 20 and n["broker"] == CFG.broker
    assert world.pot().trades_today == 0                          # a dry run is no trade


def test_a_dry_run_refuses_what_a_real_run_refuses(world):
    code, out = world.buy(None, "--dry", stop=20.5)
    refused(code, out, world, "bad_levels")
    assert world.kinds() == ["refusal"]


# ---- fail closed ---------------------------------------------------------------------------------------------------------

def test_an_unreadable_ledger_is_a_refusal(world):
    world.ledger_path.write_text("this is not a ledger\n", encoding="utf-8")
    code, out = world.buy()
    refused(code, out, world, "ledger_unreadable", record=False)
    assert out["record_written"] is False


def test_a_ledger_that_fails_its_chain_check_is_a_refusal(world):
    world.buy()
    lines = world.ledger_path.read_text(encoding="utf-8").splitlines()
    world.ledger_path.write_text("\n".join([lines[0].replace('"AAA"', '"BBB"', 1)] + lines[1:]) + "\n", encoding="utf-8")
    world.client.submitted.clear()
    code, out = world.buy()
    assert code == 1 and out["outcome"] == "refused" and "ledger_unreadable" in out["codes"]
    assert world.client.submitted == []


def test_an_unreadable_config_is_a_refusal(world, monkeypatch):
    world.deps.config_path = world.tmp / "nope.yaml"
    code, out = world.buy()
    assert code == 1 and "config_unreadable" in out["codes"] and world.client.submitted == []


def test_unreadable_limits_are_a_refusal(world):
    world.deps.limits_path = world.tmp / "nope.yaml"
    code, out = world.buy()
    assert code == 1 and "config_unreadable" in out["codes"] and world.client.submitted == []


def test_a_broker_that_cannot_be_built_is_a_refusal_naming_only_the_type(world):
    world.broker_boom = RuntimeError("APCA key=SECRET-VALUE")
    code, out = world.buy()
    refused(code, out, world, "broker_unavailable")
    assert "SECRET-VALUE" not in json.dumps(out) and "SECRET-VALUE" not in json.dumps(world.records())
    assert "RuntimeError" in " ".join(out["reasons"]) and world.kinds()[-1] == "refusal"


def test_a_missing_decision_argument_is_a_usage_error_not_an_order(world):
    code, out = world.run("buy")
    assert code == 2 and "error" in out and world.client.submitted == []


def test_an_unexpected_exception_is_reported_by_type_only(world, monkeypatch):
    def boom(*a, **k):
        raise ValueError("SECRET-VALUE inside")
    monkeypatch.setattr(cli, "_buy", boom)
    code, out = world.buy()
    assert code == 2 and "SECRET-VALUE" not in json.dumps(out) and out["error_type"] == "ValueError"
    assert world.client.submitted == []


# ---- status and refresh ---------------------------------------------------------------------------------------------------

def test_status_prints_the_pot_state_and_writes_nothing(world):
    seed_trade(world, "dt-2026-12-10-1-x", sym="BBB", qty=20, px=20.0, stop=19.5, target=21.0)
    world.clock.t = NOW
    before = world.ledger_path.read_text(encoding="utf-8")
    code, out = world.run("status")
    assert code == 0 and out["ok"] is True and out["broker"] == "alpaca_paper_dt"
    assert out["cash"] == pytest.approx(1600.0) and out["trades_today"] == 1 and out["trades_remaining"] == 2
    assert out["positions"] == [{"symbol": "BBB", "qty": 20.0, "avg_entry": 20.0, "stop": 19.5, "target": 21.0}]
    assert out["equity"] == pytest.approx(1990.0) and out["pot_usd"] == 2000
    assert out["latches"] == {"halt": False, "daily_loss_stop": False, "derisk": False}
    assert out["entries_blocked"] is False and out["max_trades_per_day"] == 3
    assert out["entry_window"]["first"] == "09:35" and out["entry_window"]["last"] == "15:20"
    assert out["entry_window"]["flat_by"] == "15:50" and out["entry_window"]["open_now"] is True
    assert out["market"]["is_open"] is True
    assert world.ledger_path.read_text(encoding="utf-8") == before


def test_status_on_a_fresh_pot_and_with_no_market_clock(world):
    world.clock_answer = RuntimeError("no keys")
    code, out = world.run("status")
    assert code == 0 and out["cash"] == 2000 and out["positions"] == [] and out["trades_remaining"] == 3
    assert out["entry_window"] is None and out["market"] == {"error_type": "RuntimeError"}
    assert not world.ledger_path.exists()


def test_status_of_an_unreadable_ledger_says_so_and_exits_1(world):
    world.ledger_path.write_text("junk\n", encoding="utf-8")
    code, out = world.run("status")
    assert code == 1 and out["ok"] is False and out["entries_blocked"] is True


def test_refresh_writes_the_fills_and_prints_what_changed(world):
    code, buy = world.buy()
    coid = buy["client_order_id"]
    stop_leg = NS(id="s1", client_order_id="leg-s", status=NS(value="new"), side=NS(value="sell"), qty="20",
                  filled_qty="0", filled_avg_price=None, symbol="AAA", legs=None, group_id=None, group_role=None,
                  type="stop", stop_price=19.5, limit_price=None)
    tgt_leg = NS(id="t1", client_order_id="leg-t", status=NS(value="new"), side=NS(value="sell"), qty="20",
                 filled_qty="0", filled_avg_price=None, symbol="AAA", legs=None, group_id=None, group_role=None,
                 type="limit", stop_price=None, limit_price=21.0)
    world.client.orders[coid] = NS(id="o-1", client_order_id=coid, status=NS(value="filled"), side=NS(value="buy"),
                                   qty="20", filled_qty="20", filled_avg_price=20.01, symbol="AAA",
                                   legs=[stop_leg, tgt_leg], group_id=None, group_role=None, type="market",
                                   stop_price=None, limit_price=None)
    code, out = world.run("refresh")
    assert code == 0 and out["updated"] == [coid] and out["errors"] == []
    assert [(f["symbol"], f["side"], f["qty"], f["price"], f["leg"]) for f in out["fills"]] == \
        [("AAA", "buy", 20.0, 20.01, None)]
    assert out["pot"]["cash"] == pytest.approx(2000 - 20 * 20.01) and out["pot"]["positions"][0]["symbol"] == "AAA"
    code, again = world.run("refresh")                           # nothing new: nothing written
    assert code == 0 and again["fills"] == [] and again["new_records"] == []
    # the stop leg fills: the exit is read by the pot
    stop_leg.status, stop_leg.filled_qty, stop_leg.filled_avg_price = NS(value="filled"), "20", 19.5
    tgt_leg.status = NS(value="canceled")
    code, out = world.run("refresh")
    assert [(f["side"], f["leg"], f["price"]) for f in out["fills"]] == [("sell", "stop_loss", 19.5)]
    s = world.pot()
    assert s.positions == () and s.realized_total == pytest.approx(20 * (19.5 - 20.01))
    assert out["pot"]["positions"] == [] and out["pot"]["trades_today"] == 1


def test_refresh_reports_a_lookup_error_by_type_only(world):
    code, buy = world.buy()
    code, out = world.run("refresh")                              # the fake has no such order: KeyError
    assert code == 0 and out["errors"] == [{"client_order_id": buy["client_order_id"], "error_type": "KeyError"}]


def test_refresh_writes_the_latch_note_when_a_stop_out_trips_the_halt(world):
    world.quote_answer = good_quote(bid=99.99, ask=100.0)
    code, buy = world.buy(entry=100.0, stop=98.0, target=110.0)
    assert code == 0 and buy["qty"] == 5
    coid = buy["client_order_id"]
    leg = NS(id="s1", client_order_id="leg-s", status=NS(value="filled"), side=NS(value="sell"), qty="5",
             filled_qty="5", filled_avg_price=1.0, symbol="AAA", legs=None, group_id=None, group_role=None,
             type="stop", stop_price=98.0, limit_price=None)          # gapped through the stop: -$495, 24.75%
    world.client.orders[coid] = NS(id="o-1", client_order_id=coid, status=NS(value="filled"), side=NS(value="buy"),
                                   qty="5", filled_qty="5", filled_avg_price=100.0, symbol="AAA", legs=[leg],
                                   group_id=None, group_role=None, type="market", stop_price=None, limit_price=None)
    code, out = world.run("refresh")
    assert code == 0 and out["pot"]["latches"]["halt"] is True
    notes = [r["payload"] for r in world.records() if r["kind"] == "note" and r["payload"].get("msg") == safety.LATCH_SET_NOTE]
    assert len(notes) == 1 and world.pot().halt_note_standing
    code, again = world.run("refresh")
    assert [r["payload"].get("msg") for r in world.records() if r["kind"] == "note"].count(safety.LATCH_SET_NOTE) == 1


# ---- ADR-0062: `sell`, the one way the session sells (chunk 35.23) -----------------------------------------------------
# The real adapter runs on a stateful fake account (orders, bracket legs, positions): a sell the legs still hold is
# refused by the fake as Alpaca refuses it. Fake clock, fake sleep, no network, no keys.

SELL_REASON = "DAL has sat at -0.3R for two hours; ABC is breaking out and the cash is better there."


def _sorder(coid, oid, symbol, side, qty, status="new", filled=0, avg=None, typ="market", legs=None, group=None,
            role=None, stop=None, limit=None):
    return NS(id=oid, client_order_id=coid, status=NS(value=status), side=NS(value=side), qty=str(qty),
              filled_qty=str(filled), filled_avg_price=None if avg is None else str(avg), symbol=symbol,
              legs=legs, group_id=group, group_role=role, type=typ, stop_price=stop, limit_price=limit,
              order_class="simple", asset_class="us_equity")


class SellAccount:
    """A stateful fake of alpaca's TradingClient: open orders with their legs, and the account's positions. A leg
    holds its shares, so a sell is refused unless the legs are gone."""

    def __init__(self):
        self.orders, self.positions = [], {}
        self.submitted, self.cancelled = [], []
        self.sell_mode = "fill"          # fill | pending | partial | rejected | raise
        self.sell_price = 20.40
        self.partial_qty = 8
        self.cancel_polls = 0            # a cancel stays pending_cancel for this many order listings
        self.cancel_boom = set()         # order ids whose cancel raises
        self.leg_race = False
        self.list_boom = None
        self._taken, self._pending, self._partial = set(), {}, []
        self._n, self.elapsed = 0, 0.0

    def bracket(self, symbol="AAA", qty=20, avg=20.0, n=1, stop=19.5, target=21.0, prefix="dt-"):
        coid = f"{prefix}2026-12-10-{n}-{uuid.uuid4()}"
        oid = f"p-{symbol}-{n}"
        legs = [_sorder(f"leg-s-{oid}", f"s-{oid}", symbol, "sell", qty, status="held", typ="stop", group=oid,
                        role="stop_loss", stop=stop),
                _sorder(f"leg-t-{oid}", f"t-{oid}", symbol, "sell", qty, status="new", typ="limit", group=oid,
                        role="take_profit", limit=target)]
        o = _sorder(coid, oid, symbol, "buy", qty, status="filled", filled=qty, avg=avg, legs=legs, group=oid)
        self.orders.append(o)
        self.positions[symbol] = self.positions.get(symbol, 0) + qty
        return o

    def plain(self, coid, symbol, side="buy", qty=5, status="new"):
        o = _sorder(coid, f"x-{coid}", symbol, side, qty, status=status, typ="limit")
        self.orders.append(o)
        return o

    def _open(self, o):
        return str(o.status.value) not in aa.FINAL_STATUSES

    def held_by_legs(self, symbol):
        return sum(max([float(leg.qty) for leg in (o.legs or []) if self._open(leg)] or [0.0])
                   for o in self.orders if o.symbol == symbol)       # a bracket's two legs hold the shares once

    def get_account(self):      # the adapter's own governor check of a plain sell reads the account, as the flatten's does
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
        self.elapsed += seconds
        for o in self._partial:                     # a partly filled sell ends, the rest cancelled by the broker
            if self.elapsed >= 2 and self._open(o):
                o.status = NS(value="canceled")

    def get_orders(self, filter=None):
        if self.list_boom:
            raise self.list_boom
        self._tick()
        return list(self.orders)

    def _find(self, oid):
        for o in self.orders:
            if o.id == oid:
                return o, None
            for leg in o.legs or []:
                if leg.id == oid:
                    return leg, o
        return None, None

    def cancel_order_by_id(self, oid):
        if oid in self.cancel_boom:
            raise RuntimeError("cancel refused")
        self.cancelled.append(oid)
        o, parent = self._find(oid)
        if self.leg_race and parent is not None:
            if oid in self._taken:
                o.status = NS(value="canceled")
                raise RuntimeError("order is not cancelable")
            self._taken.update(leg.id for leg in parent.legs if leg.id != oid)
        if self._open(o):
            if self.cancel_polls:
                o.status = NS(value="pending_cancel")
                self._pending[o.id] = o
            else:
                o.status = NS(value="canceled")

    def get_order_by_id(self, oid, filter=None):
        o, _p = self._find(oid)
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
        coid, oid = f["client_order_id"], f"sell-{self._n}"
        if self.sell_mode == "pending":
            o = _sorder(coid, oid, sym, "sell", qty, status="accepted")
        elif self.sell_mode == "rejected":
            o = _sorder(coid, oid, sym, "sell", qty, status="rejected")
        elif self.sell_mode == "partial":
            o = _sorder(coid, oid, sym, "sell", qty, status="partially_filled", filled=self.partial_qty,
                        avg=self.sell_price)
            self.positions[sym] -= self.partial_qty
            self._partial.append(o)
        else:
            o = _sorder(coid, oid, sym, "sell", qty, status="filled", filled=qty, avg=self.sell_price)
            self.positions[sym] -= qty
        self.orders.append(o)
        return o

    def fill_now(self, o):
        """The broker fills a sell that was working."""
        q = float(o.qty) - float(o.filled_qty)
        o.status, o.filled_qty, o.filled_avg_price = NS(value="filled"), str(o.qty), str(self.sell_price)
        self.positions[o.symbol] -= q


class SellWorld:
    def __init__(self, tmp_path, clock, monkeypatch):
        self.tmp, self.clock = tmp_path, clock
        self.ledger_path = tmp_path / "dt-ledger.jsonl"
        self.acct = SellAccount()
        self.client = self.acct                    # `refused()` reads the client's `submitted`
        self.clock_answer = open_clock()
        self.quote_answer = good_quote(bid=20.40, ask=20.41)
        self.sleeps, self.seeded_orders, self.built = [], 0, 0
        self.broker_boom = None
        self.stop_path = tmp_path / "NOSTOP"
        self.deps = cli.Deps(now=lambda: self.clock.t, clock=self._clock, quote=self._quote,
                             make_broker=self._broker, stop_path=self.stop_path)
        monkeypatch.setattr(cli, "_sleep", self._sleep)

    def _sleep(self, seconds):
        self.sleeps.append(seconds)
        self.clock.t += timedelta(seconds=seconds)
        self.acct.advance(seconds)

    def _clock(self):
        if isinstance(self.clock_answer, Exception):
            raise self.clock_answer
        return self.clock_answer

    def _quote(self, symbol):
        if isinstance(self.quote_answer, Exception):
            raise self.quote_answer
        return self.quote_answer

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

    def hold(self, symbol="AAA", qty=20, avg=20.0, stop=19.5, target=21.0, n=1, in_ledger=True, in_account=True):
        """A filled bracket in the account and, as the real adapter writes it, in the pot's ledger."""
        o = self.acct.bracket(symbol, qty, avg, n, stop, target) if in_account else None
        if in_ledger:
            coid = o.client_order_id if o is not None else f"dt-2026-12-10-{n}-{uuid.uuid4()}"
            led = ledger_mod.Ledger(self.ledger_path)
            led.append("order", {"order": {"symbol": symbol, "side": "buy", "qty": qty, "est_price": avg,
                                           "order_type": "market", "asset_class": "us_equity"},
                                 "broker": CFG.broker, "client_order_id": coid, "sent_as": "bracket",
                                 "stop_price": stop, "target_price": target})
            led.append("fill", {"symbol": symbol, "side": "buy", "qty": float(qty), "price": avg,
                                "order_id": "o-" + coid, "client_order_id": coid, "status": "filled",
                                "broker": CFG.broker})
            self.seeded_orders += 1
        return o

    def run(self, *args, tick=10):
        self.clock.advance(tick)
        buf = io.StringIO()
        code = cli.main(["--ledger", str(self.ledger_path), *args], env=dict(ENV), out=buf, deps=self.deps)
        return code, json.loads(buf.getvalue())

    def inputs(self):
        t = (self.clock.t - timedelta(minutes=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
        return ["--input", "bars", "AAA 5Min", t, "--input", "quote", "ABC quote", t]

    def sell(self, symbol="AAA", reason=SELL_REASON, *extra, inputs=True):
        args = ["sell", "--symbol", symbol]
        if reason is not None:
            args += ["--reason", reason]
        return self.run(*args, *(self.inputs() if inputs else []), *extra)

    def records(self):
        return list(ledger_mod.Ledger(self.ledger_path)) if self.ledger_path.exists() else []

    def kinds(self):
        return [r["kind"] for r in self.records()]

    def append(self, kind, payload):
        return ledger_mod.Ledger(self.ledger_path).append(kind, payload)

    def pot(self):
        return pot.from_ledger(str(self.ledger_path), CFG, self.clock.t)

    def nothing_cancelled_or_sent(self):
        assert self.acct.cancelled == [] and self.acct.submitted == []


@pytest.fixture
def sw(tmp_path, clock, monkeypatch):
    return SellWorld(tmp_path, clock, monkeypatch)


SELL_COID = re.compile(r"^dt-2026-12-10-s-\d+-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def sell_refused(code, out, w, *codes):
    last = refused(code, out, w, *codes)
    w.nothing_cancelled_or_sent()
    assert last["command"] == "sell"
    return last


# -- the record shape ------------------------------------------------------------------------------------------------

def sell_obj(**over):
    d = {"symbol": "AAA", "reason": "swap to a better setup", "cash_for": "ABC",
         "inputs": [{"kind": "bars", "ref": "AAA 5Min", "time": "2026-12-10T14:55:00Z"}],
         "written_at": "2026-12-10T14:59:30Z"}
    d.update(over)
    return d


def test_a_good_sell_record_parses_and_keeps_its_words():
    s = dec.parse_sell(sell_obj(), NOW)
    assert (s.symbol, s.cash_for, s.reason) == ("AAA", "ABC", "swap to a better setup")
    assert s.record() == sell_obj()
    assert dec.parse_sell(sell_obj(cash_for="none yet"), NOW).cash_for == dec.NONE_YET


@pytest.mark.parametrize("over,needle", [
    ({"symbol": "aaa"}, "symbol"), ({"symbol": "TOOLONG"}, "symbol"), ({"reason": ""}, "reason"),
    ({"reason": "   "}, "reason"), ({"reason": 5}, "reason"), ({"reason": "x" * 3000}, "reason"),
    ({"cash_for": ""}, "cash_for"), ({"cash_for": "None Yet"}, "cash_for"), ({"cash_for": "abc"}, "cash_for"),
    ({"inputs": []}, "inputs"),
    ({"inputs": [{"kind": "tweet", "ref": "x", "time": "2026-12-10T14:55:00Z"}]}, "inputs[0].kind"),
    ({"inputs": [{"kind": "bars", "ref": "", "time": "2026-12-10T14:55:00Z"}]}, "inputs[0].ref"),
    ({"inputs": [{"kind": "bars", "ref": "x", "time": "2026-12-10T16:55:00Z"}]}, "in the future"),
    ({"inputs": [{"kind": "bars", "ref": "x"}]}, "inputs[0]"),
    ({"written_at": "2026-12-10T15:30:00Z"}, "in the future"), ({"written_at": "yesterday"}, "written_at")])
def test_a_bad_sell_record_is_refused_and_says_which_field(over, needle):
    with pytest.raises(dec.DecisionError) as e:
        dec.parse_sell(sell_obj(**over), NOW)
    assert any(needle in p for p in e.value.problems), e.value.problems


def test_a_sell_record_with_a_missing_or_extra_key_is_refused():
    o = sell_obj()
    del o["reason"]
    with pytest.raises(dec.DecisionError) as e:
        dec.parse_sell(o, NOW)
    assert e.value.problems == ["reason: is missing"]
    with pytest.raises(dec.DecisionError) as e:
        dec.parse_sell(sell_obj(result_usd=5), NOW)
    assert e.value.problems == ["result_usd: is not a key of a sell record"]
    with pytest.raises(dec.DecisionError):
        dec.parse_sell([], NOW)


# -- a good sell -----------------------------------------------------------------------------------------------------

def test_a_sell_writes_the_decision_first_cancels_both_legs_sends_one_market_sell_and_records_the_fill(sw):
    sw.hold()
    before = len(sw.records())
    code, out = sw.sell("AAA", SELL_REASON, "--cash-for", "ABC")
    assert code == 0 and out["outcome"] == "sold" and out["sent"] is True and out["unprotected"] is False
    assert out["codes"] == [] and out["sold_qty"] == 20 and out["sell_price"] == 20.40
    assert SELL_COID.match(out["client_order_id"])
    assert sw.acct.cancelled == ["t-p-AAA-1", "s-p-AAA-1"]          # the target first, the stop last
    assert len(sw.acct.submitted) == 1
    sent = sw.acct.submitted[0]
    assert (sent["symbol"], sent["side"], sent["qty"], sent["client_order_id"]) == \
        ("AAA", "sell", 20, out["client_order_id"])
    new = sw.records()[before:]
    kinds = [r["kind"] for r in new]
    assert kinds[0] == "decision"                                   # the decision record is the first thing written
    cancel_idx = [i for i, r in enumerate(new) if r["kind"] == "note"
                  and r["payload"]["msg"] in ("cancel_requested", "cancel_result")]
    assert len(cancel_idx) == 4 and max(cancel_idx) < kinds.index("order") < kinds.index("fill")
    assert kinds.count("decision") == 1 and kinds.count("order") == 1 and kinds.count("fill") == 1
    d = new[0]["payload"]
    assert d["action"] == "sell" and d["broker"] == CFG.broker and d["client_order_id"] == out["client_order_id"]
    assert d["decision"]["reason"] == SELL_REASON and d["decision"]["cash_for"] == "ABC"
    assert [i["kind"] for i in d["decision"]["inputs"]] == ["bars", "quote"]
    assert d["result_usd"] == 8.0 and d["result_r"] == 0.8 and d["qty"] == 20 and d["bid"] == 20.4
    assert d["avg_entry"] == 20.0 and d["stop"] == 19.5 and sorted(d["legs"]) == ["s-p-AAA-1", "t-p-AAA-1"]
    assert (out["result_usd"], out["result_r"], out["cash_for"]) == (8.0, 0.8, "ABC")
    fill = [r for r in new if r["kind"] == "fill"][0]["payload"]
    assert (fill["side"], fill["qty"], fill["price"], fill["client_order_id"]) == \
        ("sell", 20.0, 20.4, out["client_order_id"])
    s = sw.pot()
    assert s.positions == () and s.cash == pytest.approx(2000 + 20 * 0.4) and s.realized_total == pytest.approx(8.0)
    assert out["pot"]["positions"] == []


def test_the_result_so_far_is_in_dollars_and_in_r_and_a_loss_is_negative(sw):
    sw.hold(avg=20.0, stop=19.5)
    sw.quote_answer = good_quote(bid=19.70, ask=19.71)
    sw.acct.sell_price = 19.70
    code, out = sw.sell()
    assert code == 0 and out["result_usd"] == -6.0 and out["result_r"] == -0.6
    d = [r for r in sw.records() if r["kind"] == "decision"][0]["payload"]
    assert d["result_usd"] == -6.0 and d["result_r"] == -0.6 and d["cash_for"] == "none yet"
    assert d["decision"]["cash_for"] == dec.NONE_YET


def test_a_whole_position_given_as_qty_is_accepted_and_two_sells_a_day_count_up(sw):
    sw.hold("AAA", 20, n=1)
    code, out = sw.sell("AAA", SELL_REASON, "--qty", "20")
    assert code == 0 and "-s-1-" in out["client_order_id"]
    sw.hold("BBB", 10, n=2)
    code, out = sw.sell("BBB")
    assert code == 0 and "-s-2-" in out["client_order_id"]


def test_the_sell_is_one_plain_market_sell_and_places_no_stop_or_other_order(sw):
    sw.hold()
    code, out = sw.sell()
    assert code == 0 and len(sw.acct.submitted) == 1 and sw.acct.submitted[0]["side"] == "sell"
    assert [o.client_order_id for o in sw.acct.orders if o.side.value == "sell"] == [out["client_order_id"]]


def test_a_leg_the_broker_already_closed_counts_as_cancelled(sw):
    sw.hold()
    sw.acct.leg_race = True                       # cancelling one leg takes its sibling: the second cancel is refused
    code, out = sw.sell()
    assert code == 0 and out["outcome"] == "sold"
    assert len(out["legs_already_closed"]) == 1 and len(out["legs_cancelled"]) == 1


def _partner_leg_closed_at_once(acct):
    """The broker closes the OCO partner the moment one leg's cancel lands (before the next lookup)."""
    orig = acct.cancel_order_by_id

    def cancel(oid):
        _o, parent = acct._find(oid)
        orig(oid)
        if parent is not None:
            for leg in parent.legs:
                if leg.id != oid and acct._open(leg):
                    leg.status = NS(value="canceled")
    acct.cancel_order_by_id = cancel


def test_a_partner_leg_the_broker_closed_before_its_lookup_counts_as_closed_and_the_sell_goes(sw):
    """35.23: the cancel of the second leg finds it final; that is already_closed, not leg_cancel_failed."""
    sw.hold()
    _partner_leg_closed_at_once(sw.acct)
    code, out = sw.sell()
    assert code == 0 and out["outcome"] == "sold", out["reasons"]
    assert len(out["legs_already_closed"]) == 1 and len(out["legs_cancelled"]) == 1
    assert len(sw.acct.submitted) == 1


def _leg_fills_in_the_cancel_window(sw, prefix, qty, price):
    """The leg whose id starts with `prefix` fills `qty` shares as its cancel is tried, and the cancel is refused."""
    acct = sw.acct
    orig = acct.cancel_order_by_id

    def cancel(oid):
        o, _parent = acct._find(oid)
        if oid.startswith(prefix):
            o.status = NS(value="filled" if qty >= 20 else "canceled")
            o.filled_qty, o.filled_avg_price = str(qty), str(price)
            acct.positions["AAA"] -= qty
            raise RuntimeError("order is not cancelable")
        orig(oid)
    acct.cancel_order_by_id = cancel


def test_a_stop_that_fills_in_the_cancel_window_is_closed_by_leg_not_unprotected(sw):
    """35.26: the stop closed the position; the sell is not needed and must not be reported as a naked position."""
    sw.hold()
    _leg_fills_in_the_cancel_window(sw, "s-", 20, 19.5)
    code, out = sw.sell()
    assert code == 0 and out["outcome"] == "closed_by_leg", out
    assert out["unprotected"] is False and "warning" not in out and "qty_left" not in out
    assert out["legs_filled"] == ["stop_loss"] and out["sent"] is False
    assert sw.acct.submitted == []
    notes = [r["payload"] for r in sw.records() if r["kind"] == "note"]
    assert [n for n in notes if n.get("msg") == "sell_closed_by_leg" and n["legs_filled"] == ["stop_loss"]]
    assert not [n for n in notes if n.get("msg") == "sell_unprotected"]
    assert not sw.pot().positions


def test_a_target_that_fills_in_the_cancel_window_is_closed_by_leg(sw):
    sw.hold()
    _leg_fills_in_the_cancel_window(sw, "t-", 20, 21.0)
    code, out = sw.sell()
    assert code == 0 and out["outcome"] == "closed_by_leg" and out["legs_filled"] == ["take_profit"], out
    assert sw.acct.submitted == []


def test_a_leg_that_fills_part_in_the_cancel_window_leaves_only_what_is_left_to_sell(sw):
    sw.hold()
    _leg_fills_in_the_cancel_window(sw, "s-", 8, 19.5)
    code, out = sw.sell()
    assert code == 0 and out["outcome"] == "sold", out
    assert out["qty"] == 12 and out["qty_reduced_from"] == 20 and "12 of 20" in out["qty_note"]
    assert [f["qty"] for f in sw.acct.submitted] == [12]
    assert not sw.pot().positions


def test_a_refused_sell_after_a_leg_closed_the_position_is_closed_by_leg(sw, monkeypatch):
    """35.26: the recount after a refused sell. The first count (before the send) still shows the shares; the send
    is refused by the broker's cap; the second count shows the stop's fill and a flat pot."""
    sw.hold()
    counts = iter([20, 0])

    def held_now(broker, a, cfg, prefix, d):
        n = next(counts)
        if n == 0:
            sw.append("fill", {"symbol": "AAA", "side": "sell", "qty": 20.0, "price": 19.5, "leg": "stop_loss",
                               "order_id": "s-p-AAA-1", "client_order_id": "dt-2026-12-10-1-x", "status": "filled",
                               "broker": CFG.broker})
        return n
    monkeypatch.setattr(cli, "_held_now", held_now)
    sw.acct.sell_mode = "raise"                         # the broker's cap refuses the sell
    code, out = sw.sell()
    assert code == 0 and out["outcome"] == "closed_by_leg" and out["unprotected"] is False, (out["outcome"],
                                                                                          out.get("reasons"))
    assert out["legs_filled"] == ["stop_loss"]
    assert not [r for r in sw.records() if r["payload"].get("msg") == "sell_unprotected"]


def test_a_slow_cancel_is_waited_for_before_the_sell_is_sent(sw):
    sw.hold()
    sw.acct.cancel_polls = 6                      # the cancels take a few looks to land; Alpaca refuses a sell until then
    code, out = sw.sell()
    assert code == 0 and out["outcome"] == "sold" and len(sw.sleeps) >= 1 and len(sw.acct.submitted) == 1


# -- each refusal sends nothing and cancels nothing -----------------------------------------------------------------------

def test_refuses_a_symbol_the_pot_does_not_hold(sw):
    sw.hold("AAA", 20)
    code, out = sw.sell("BBB")
    sell_refused(code, out, sw, "no_position")


def test_refuses_a_symbol_another_track_holds_on_the_account(sw):
    sw.hold("AAA", 20)
    sw.acct.positions["SPY"] = 7                  # the daily track's shares
    sw.acct.plain("daily-order-1", "SPY", qty=3)
    code, out = sw.sell("SPY")
    sell_refused(code, out, sw, "no_position")


def test_refuses_a_quantity_other_than_the_whole_position(sw):
    sw.hold("AAA", 20)
    for q in ("5", "19", "21", "0", "-20", "20.5", "all", "nan"):
        code, out = sw.sell("AAA", SELL_REASON, "--qty", q)
        sell_refused(code, out, sw, "not_whole_position")


def test_refuses_a_pot_position_that_is_not_a_whole_number_of_shares(sw):
    sw.hold("AAA", 20.5)
    code, out = sw.sell()
    sell_refused(code, out, sw, "qty_not_whole")


@pytest.mark.parametrize("hh,mm,code_", [(9, 0, "outside_session"), (9, 34, "outside_session"),
                                         (15, 50, "flatten_hold"), (15, 55, "flatten_hold"),
                                         (15, 59, "flatten_hold")])
def test_refuses_a_time_outside_the_session_or_inside_the_flatten_hold(sw, hh, mm, code_):
    sw.clock.at(hh, mm)
    sw.hold()
    sw.clock.advance(-10)                         # run() ticks ten seconds first: land on the minute
    code, out = sw.sell()
    sell_refused(code, out, sw, code_)


@pytest.mark.parametrize("hh,mm", [(9, 36), (12, 0), (15, 49)])
def test_accepts_a_time_inside_the_session_up_to_the_flat_by_time(sw, hh, mm):
    sw.clock.at(hh, mm)
    sw.hold()
    code, out = sw.sell()
    assert code == 0, out


def test_an_early_close_day_holds_the_ledger_from_12_50(sw):
    sw.hold()
    sw.clock_answer = open_clock("13:00")
    sw.clock.at(12, 45)
    code, out = sw.sell()
    assert code == 0
    sw.hold("BBB", 10, n=2)
    sw.clock.at(12, 50)
    sw.clock.advance(-10)
    code, out = sw.sell("BBB")
    assert code == 1 and "flatten_hold" in out["codes"] and len(sw.acct.submitted) == 1


@pytest.mark.parametrize("answer", [{"is_open": False, "market_day": True, "date": "2026-12-10", "close": "16:00"},
                                    {"is_open": True, "market_day": False, "date": "2026-12-10", "close": "16:00"},
                                    {"is_open": True, "market_day": True, "date": "2026-12-09", "close": "16:00"},
                                    {"is_open": True, "market_day": True, "date": "2026-12-10", "close": "14:00"},
                                    RuntimeError("down")])
def test_refuses_when_the_market_is_closed_or_the_clock_cannot_say(sw, answer):
    sw.hold()
    sw.clock_answer = answer
    code, out = sw.sell()
    sell_refused(code, out, sw, "market_closed")


def test_refuses_when_the_halt_latch_is_set(sw):
    sw.hold()
    sw.append("note", {"msg": safety.LATCH_SET_NOTE, "latch": safety.HALT, "broker": CFG.broker})
    code, out = sw.sell()
    sell_refused(code, out, sw, "latch")
    assert "halt" in " ".join(out["reasons"])


def _stopped_out(w, symbol, qty, avg, stop, exit_px, n):
    """A filled bracket whose stop leg then filled at `exit_px`: a realised loss, in the adapter's record shapes."""
    w.hold(symbol, qty, avg=avg, stop=stop, n=n, in_account=False)
    coid = [r for r in w.records() if r["kind"] == "order"][-1]["payload"]["client_order_id"]
    w.append("fill", {"symbol": symbol, "side": "sell", "qty": float(qty), "price": exit_px, "order_id": "x-" + coid,
                      "client_order_id": coid, "status": "filled", "leg": "stop_loss", "broker": CFG.broker})


def test_sell_refuses_when_the_daily_loss_stop_is_on(sw):
    _stopped_out(sw, "BBB", 100, 20.0, 19.0, 19.0, 1)           # -$100 today: over the 3% stop
    sw.hold("AAA", 20, n=2)
    assert sw.pot().daily_loss_stop
    code, out = sw.sell("AAA")
    sell_refused(code, out, sw, "latch")
    assert "daily_loss_stop" in " ".join(out["reasons"])


def test_refuses_when_de_risk_is_on(sw):
    _stopped_out(sw, "BBB", 50, 20.0, 19.0, 14.0, 1)            # -$300 on a $2,000 pot: 15% below the peak
    sw.hold("AAA", 20, n=2)
    s = sw.pot()
    assert s.derisk and not s.halt_latched
    code, out = sw.sell("AAA")
    sell_refused(code, out, sw, "latch")
    assert "de-risk" in " ".join(out["reasons"])


def test_refuses_when_the_stop_flag_is_set_before_any_leg_is_cancelled(sw):
    sw.hold()
    sw.stop_path.write_text("stop", encoding="utf-8")
    code, out = sw.sell()
    sell_refused(code, out, sw, "stop_flag")


def test_the_reason_is_mandatory(sw):
    sw.hold()
    code, out = sw.sell("AAA", None)
    assert code == 2 and "error" in out
    sw.nothing_cancelled_or_sent()
    assert sw.built == 0
    code, out = sw.sell("AAA", "   ")
    sell_refused(code, out, sw, "decision_invalid")
    last = [r for r in sw.records() if r["kind"] == "refusal"][-1]["payload"]
    assert last["decision"]["symbol"] == "AAA"          # the refused attempt is kept in the refusal


def test_the_inputs_are_mandatory_and_checked(sw):
    sw.hold()
    code, out = sw.sell("AAA", SELL_REASON, inputs=False)
    sell_refused(code, out, sw, "decision_invalid")
    code, out = sw.run("sell", "--symbol", "AAA", "--reason", SELL_REASON, "--input", "bars", "x")
    assert code == 2 and "error" in out
    code, out = sw.run("sell", "--symbol", "AAA", "--reason", SELL_REASON, "--input", "tweet", "x",
                       "2026-12-10T14:55:00Z")
    sell_refused(code, out, sw, "decision_invalid")


@pytest.mark.parametrize("val", ["abc", "", "ABCDEFG", "none"])
def test_the_trade_the_cash_is_for_is_a_symbol_or_none_yet(sw, val):
    sw.hold()
    code, out = sw.sell("AAA", SELL_REASON, "--cash-for", val)
    sell_refused(code, out, sw, "decision_invalid")


def test_refuses_when_the_ledger_and_the_broker_do_not_show_the_same_quantity(sw):
    sw.hold("AAA", 20)
    sw.acct.orders[0].filled_qty = "15"           # the broker shows 15 filled; the ledger says 20
    code, out = sw.sell()
    sell_refused(code, out, sw, "position_mismatch")
    assert "refresh" in " ".join(out["reasons"])


def test_refuses_when_the_broker_holds_more_than_the_ledger_shows(sw):
    sw.hold("AAA", 20)
    sw.hold("AAA", 5, n=2, in_ledger=False)       # a dt- bracket the ledger has no record of
    code, out = sw.sell()
    sell_refused(code, out, sw, "position_mismatch")


def test_refuses_when_the_broker_holds_nothing_of_it(sw):
    sw.hold("AAA", 20, in_account=False)          # the position was stopped out at the broker; the ledger is behind
    code, out = sw.sell()
    sell_refused(code, out, sw, "position_mismatch")


def test_refuses_while_another_dt_order_of_the_symbol_is_open(sw):
    sw.hold("AAA", 20)
    pending_buy = sw.acct.plain("dt-2026-12-10-2-pending-buy", "AAA", side="buy", qty=5)
    code, out = sw.sell()
    sell_refused(code, out, sw, "order_open")
    pending_buy.status = NS(value="canceled")
    sw.acct.plain("dt-2026-12-10-s-9-an-earlier-sell", "AAA", side="sell", qty=20)      # a sell already working
    code, out = sw.sell()
    sell_refused(code, out, sw, "order_open")


@pytest.mark.parametrize("q,code_", [(good_quote(bid=0, ask=0), "quote_unavailable"),
                                     (good_quote(bid=None), "quote_unavailable"),
                                     (good_quote(bid=20.5, ask=20.4), "quote_crossed"),
                                     (good_quote(crossed=True), "quote_crossed"),
                                     (good_quote(quote_age_seconds=61), "quote_stale"),
                                     (good_quote(stale=True), "quote_stale"),
                                     (RuntimeError("down"), "quote_unavailable"), ("junk", "quote_unavailable")])
def test_refuses_a_missing_stale_or_crossed_quote(sw, q, code_):
    sw.hold()
    sw.quote_answer = q
    code, out = sw.sell()
    sell_refused(code, out, sw, code_)


def test_refuses_a_position_with_no_stop_to_measure_r_against(sw):
    sw.hold("AAA", 20, stop=None, target=None)
    code, out = sw.sell()
    sell_refused(code, out, sw, "no_risk_basis")


def test_sell_refuses_when_the_governor_refuses(sw, monkeypatch):
    sw.hold()
    monkeypatch.setattr(governor, "ALWAYS_BLOCKED", frozenset({"AAA"}))
    code, out = sw.sell()
    sell_refused(code, out, sw, "governor")


def test_refuses_when_the_ledger_fails_its_chain_check(sw):
    sw.hold()
    lines = sw.ledger_path.read_text(encoding="utf-8").splitlines()
    lines[0] = lines[0].replace("AAA", "ZZZ")
    sw.ledger_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    code, out = sw.sell()
    assert code == 1 and out["outcome"] == "refused" and "ledger_unreadable" in out["codes"]
    sw.nothing_cancelled_or_sent()


def test_refuses_when_the_config_cannot_be_read(sw):
    sw.hold()
    sw.deps.config_path = sw.tmp / "missing.yaml"
    code, out = sw.sell()
    assert code == 1 and "config_unreadable" in out["codes"]
    sw.nothing_cancelled_or_sent()


def test_refuses_when_the_broker_cannot_be_built_or_read(sw):
    sw.hold()
    sw.broker_boom = RuntimeError("keys")
    code, out = sw.sell()
    sell_refused(code, out, sw, "broker_unavailable")
    sw.broker_boom = None
    sw.acct.list_boom = RuntimeError("down")
    code, out = sw.sell()
    sell_refused(code, out, sw, "broker_unreadable")


def test_a_failure_to_write_the_decision_record_stops_everything(sw, monkeypatch):
    sw.hold()
    real = cli._write

    def no_decision(ledger, kind, payload, path):
        return False if kind == "decision" else real(ledger, kind, payload, path)
    monkeypatch.setattr(cli, "_write", no_decision)
    code, out = sw.sell()
    sell_refused(code, out, sw, "ledger_write_failed")
    assert "decision" not in sw.kinds()


def test_there_is_no_flag_for_a_real_account_on_sell_either(sw):
    code, out = sw.run("sell", "--symbol", "AAA", "--reason", "x", "--live")
    assert code == 2 and sw.built == 0


# -- a failed leg cancel sends no sell ---------------------------------------------------------------------------------

def test_a_failed_cancel_of_the_first_leg_sends_no_sell_and_leaves_the_position_protected(sw):
    sw.hold()
    sw.acct.cancel_boom = {"t-p-AAA-1"}
    code, out = sw.sell()
    assert code == 1 and out["outcome"] == "cancel_failed" and out["sent"] is False
    assert out["codes"] == ["leg_cancel_failed"] and out["protection_reduced"] is False
    assert sw.acct.submitted == [] and sw.acct.cancelled == []
    assert out["legs_cancelled"] == [] and sorted(out["legs_left_open"]) == ["s-p-AAA-1", "t-p-AAA-1"]
    assert sw.kinds().count("order") == sw.seeded_orders
    assert "decision" in sw.kinds()               # the decision was written first, as ever
    assert sw.pot().positions[0].qty == 20


def test_a_failed_cancel_of_the_stop_leg_sends_no_sell_and_says_the_protection_is_reduced(sw):
    sw.hold()
    sw.acct.cancel_boom = {"s-p-AAA-1"}           # the target went; the stop did not
    code, out = sw.sell()
    assert code == 1 and out["outcome"] == "cancel_failed" and out["sent"] is False
    assert out["codes"] == ["leg_cancel_failed"] and out["protection_reduced"] is True
    assert out["legs_cancelled"] == ["t-p-AAA-1"] and out["legs_left_open"] == ["s-p-AAA-1"]
    assert sw.acct.submitted == [] and "reduced" in out["warning"]
    notes = [r["payload"] for r in sw.records() if r["kind"] == "note" and r["payload"].get("msg") == "sell_stopped"]
    assert len(notes) == 1 and notes[0]["code"] == "leg_cancel_failed"
    assert sw.pot().positions[0].qty == 20          # the stop leg is still at the broker: still protected


def test_cancels_that_never_land_send_no_sell(sw):
    sw.hold()
    sw.acct.cancel_polls = 1000                   # pending_cancel for ever
    code, out = sw.sell()
    assert code == 1 and out["outcome"] == "cancel_failed" and out["codes"] == ["leg_cancel_unconfirmed"]
    assert sw.acct.submitted == [] and len(sw.sleeps) >= 1


# -- a sell that fails after the legs are cancelled leaves the position without a stop, loudly ---------------------------

def unprotected(code, out, w, cause, left=20):
    assert code == 1 and out["outcome"] == "unprotected" and out["unprotected"] is True
    assert out["codes"] == ["position_unprotected", cause]
    assert "WITHOUT A STOP" in out["warning"] and out["reasons"][0].startswith("position_unprotected:")
    assert out["qty_left"] == left
    assert sorted(out["legs_cancelled"]) == ["s-p-AAA-1", "t-p-AAA-1"]            # the legs are gone ...
    note = [r["payload"] for r in w.records() if r["kind"] == "note" and r["payload"].get("msg") == "sell_unprotected"]
    assert len(note) == 1 and note[0]["cause"] == cause and note[0]["qty_left"] == left
    assert note[0]["broker"] == CFG.broker
    assert w.pot().positions[0].qty == pytest.approx(left)                        # ... and the pot still holds the rest
    assert len(w.acct.submitted) == 1                                             # no stop is re-placed


def test_a_sell_the_broker_rejects_leaves_the_position_without_a_stop_and_says_so(sw):
    sw.hold()
    sw.acct.sell_mode = "rejected"
    code, out = sw.sell()
    unprotected(code, out, sw, "sell_refused")
    assert out["sold_qty"] == 0 and "refusal" in sw.kinds()


def test_a_sell_whose_send_raises_leaves_the_position_without_a_stop_and_says_to_refresh(sw):
    sw.hold()
    sw.acct.sell_mode = "raise"
    code, out = sw.sell()
    assert code == 1 and out["outcome"] == "unprotected" and out["sent"] is None
    assert out["codes"] == ["position_unprotected", "sell_unknown"] and "WITHOUT A STOP" in out["warning"]
    assert any("refresh" in x for x in out["reasons"])
    assert sw.pot().positions[0].qty == 20


def test_a_sell_that_never_fills_is_followed_then_left_working_and_the_position_is_unprotected(sw):
    sw.hold()
    sw.acct.sell_mode = "pending"
    code, out = sw.sell()
    unprotected(code, out, sw, "sell_working")
    assert out["sold_qty"] == 0 and out["sell_price"] is None
    assert len(sw.sleeps) == cli.SELL_SETTLE_TRIES - 1                           # it looked, and gave up, in bounded time
    working = [o for o in sw.acct.orders if o.client_order_id == out["client_order_id"]][0]
    assert working.status.value == "accepted"                                    # not cancelled: it is still working
    sw.acct.fill_now(working)                                                    # the broker fills it later: refresh sees it
    code, ref = sw.run("refresh")
    assert code == 0 and [(f["side"], f["qty"]) for f in ref["fills"]] == [("sell", 20.0)]
    assert sw.pot().positions == ()


def test_a_partly_filled_sell_records_the_part_and_leaves_the_rest_without_a_stop(sw):
    sw.hold()
    sw.acct.sell_mode = "partial"
    code, out = sw.sell()
    unprotected(code, out, sw, "sell_partial", left=12)
    assert out["sold_qty"] == 8 and out["sell_price"] == 20.4
    fills = [r["payload"] for r in sw.records() if r["kind"] == "fill" and r["payload"].get("side") == "sell"]
    assert [(f["qty"], f["client_order_id"]) for f in fills] == [(8.0, out["client_order_id"])]
    assert sw.pot().positions[0].qty == pytest.approx(12)
    # the session may sell what is left: the whole position now is 12, and there are no legs to cancel
    sw.acct.sell_mode = "fill"
    before_cancels = list(sw.acct.cancelled)
    code, again = sw.sell()
    assert code == 0 and again["qty"] == 12 and again["outcome"] == "sold" and "-s-2-" in again["client_order_id"]
    assert sw.acct.cancelled == before_cancels and sw.pot().positions == ()


def test_a_sell_never_sends_more_than_the_pot_holds_even_if_the_account_holds_more(sw):
    sw.hold("AAA", 20)
    sw.acct.positions["AAA"] += 5                 # another track's shares of the same symbol
    code, out = sw.sell()
    assert code == 0 and sw.acct.submitted[0]["qty"] == 20 and sw.acct.positions["AAA"] == 5


def test_following_the_sell_stops_at_the_flat_by_time(sw):
    sw.hold()
    sw.acct.sell_mode = "pending"
    sw.clock.at(15, 49)
    sw.clock.advance(45)                           # 15:49:45, then run() ticks ten seconds: 15:49:55, still the session
    code, out = sw.sell()
    assert code == 1 and out["codes"] == ["position_unprotected", "sell_working"]
    assert len(sw.sleeps) <= 3                     # the flatten's hold began: it stops looking, it does not wait it out


def test_a_sell_after_a_sell_finds_nothing_left_to_sell(sw):
    sw.hold()
    code, out = sw.sell()
    assert code == 0
    code, out = sw.sell()
    assert code == 1 and "no_position" in out["codes"]
    assert len(sw.acct.submitted) == 1


def test_a_sell_is_written_in_shapes_the_pot_the_report_and_the_calllog_read(sw, tmp_path, monkeypatch):
    from engine.daytrade import calllog, report
    monkeypatch.setattr(calllog, "CALLS_DIR", tmp_path / "calls")
    sw.hold()
    code, out = sw.sell("AAA", SELL_REASON, "--cash-for", "ABC")
    assert code == 0
    rec = report.build(sw.records(), CFG, datetime(2026, 12, 10).date(), now=sw.clock.t + timedelta(minutes=1),
                       ledger_info={"verified": True, "records": len(sw.records()), "path": None})
    assert rec["pnl"]["realized_today"] == pytest.approx(8.0)
    lines = [json.loads(x) for f in (tmp_path / "calls").glob("*.jsonl") for x in f.read_text().splitlines()]
    assert lines and "sell" in lines[-1]["args"] and "--reason" in lines[-1]["args"]
    assert SELL_REASON not in json.dumps(lines)


# ---- the cannot-do-wrong static tests ---------------------------------------------------------------------------------------

ORDER_METHODS = {"submit_bracket", "sell_by_prefix", "cancel_by_id"}
EVERY_ORDER_CALL = ORDER_METHODS | {"submit", "submit_order", "cancel_stale", "cancel_order_by_id", "cancel_orders",
                                    "close_position", "close_all_positions", "replace_order_by_id"}
ORDER_SCRIPTS = {"daytrade_order.py", "daytrade_flatten.py"}       # the flatten script is chunk 35.7's


def _py(*dirs):
    for d in dirs:
        for p in sorted((ROOT / d).rglob("*.py")):
            if "__pycache__" not in p.parts:
                yield p


def _names(path, wanted):
    """The wanted names a module uses as an attribute, a bare name, an import or a def. Strings and comments do
    not count."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    hit = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and n.attr in wanted:
            hit.add(n.attr)
        elif isinstance(n, ast.Name) and n.id in wanted:
            hit.add(n.id)
        elif isinstance(n, ast.alias) and n.name in wanted:
            hit.add(n.name)
    return hit


def test_only_the_order_script_and_later_the_flatten_script_reference_the_day_trading_order_methods():
    offenders = {}
    for p in _py("scripts", "engine"):
        if p.name in ORDER_SCRIPTS or p == ROOT / "engine" / "alpaca_adapter.py":
            continue
        hit = _names(p, ORDER_METHODS)
        if hit:
            offenders[str(p.relative_to(ROOT))] = sorted(hit)
    assert offenders == {}
    assert _names(ROOT / "scripts" / "daytrade_order.py", {"submit_bracket"}) == {"submit_bracket"}


def test_nothing_else_of_the_day_trading_track_calls_any_order_method():
    offenders = {}
    for p in list(_py("engine/daytrade")) + [ROOT / "scripts" / "daytrade_data.py"]:
        hit = _names(p, EVERY_ORDER_CALL)
        if hit:
            offenders[str(p.relative_to(ROOT))] = sorted(hit)
    assert offenders == {}


def test_the_order_script_calls_no_order_method_but_the_bracket_the_sell_and_its_cancel():
    used = _names(ROOT / "scripts" / "daytrade_order.py", EVERY_ORDER_CALL)
    assert used <= {"submit_bracket", "sell_by_prefix", "cancel_by_id"}, used     # ADR-0062 item 1: `sell` only


def test_the_sell_and_the_cancel_are_called_only_inside_the_sell_command_and_with_the_pots_prefix():
    """sell_by_prefix and cancel_by_id appear in one function, the sell's, and each call passes the config's `dt-`
    prefix (the adapter refuses any order without it): no other command of the script can sell or cancel."""
    tree = ast.parse((ROOT / "scripts" / "daytrade_order.py").read_text(encoding="utf-8"))
    homes = {}
    for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
        for n in ast.walk(fn):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                    and n.func.attr in ("sell_by_prefix", "cancel_by_id"):
                homes.setdefault(n.func.attr, set()).add(fn.name)
                assert any(isinstance(x, ast.Name) and x.id == "prefix" for x in n.args), (n.func.attr, n.lineno)
    assert set(homes) == {"sell_by_prefix", "cancel_by_id"}
    assert homes["sell_by_prefix"] == homes["cancel_by_id"] == {"_sell_checked"}
    src = (ROOT / "scripts" / "daytrade_order.py").read_text(encoding="utf-8")
    assert src.count("_sell_checked(") == 2          # its def and the one caller, `_sell`


def _imports_daytrade(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module and (n.module == "engine.daytrade" or n.module.startswith("engine.daytrade.")):
            return True
        if isinstance(n, ast.ImportFrom) and n.module == "engine" and any(a.name == "daytrade" for a in n.names):
            return True
        if isinstance(n, ast.Import) and any(a.name == "engine.daytrade" or a.name.startswith("engine.daytrade.") for a in n.names):
            return True
    return False


def test_nothing_in_the_daily_path_imports_the_day_trading_track():
    offenders = []
    for p in _py("scripts", "engine"):
        rel = p.relative_to(ROOT)
        if rel.parts[:2] == ("engine", "daytrade") or rel.name.startswith("daytrade_"):
            continue
        # The one named reader (owner, 2026-12-11, plan 38, ADR-0059): the weekly review reads the pot's record
        # and belongs to neither track; tests/test_daytrade_isolation.py pins that it only reads.
        # The second named reader (owner, 2026-12-14, plan 41, ADR-0066): scripts/cockpit_limits.py reads the config
        # through engine.daytrade.config only; tests/test_cockpit_limits_isolation.py pins that.
        if rel.as_posix() in ("scripts/weekly/stock_track.py", "scripts/cockpit_limits.py"):
            continue
        if _imports_daytrade(p):
            offenders.append(str(rel))
    assert offenders == []


def test_the_script_cannot_be_pointed_at_a_live_account():
    src = (ROOT / "scripts" / "daytrade_order.py").read_text(encoding="utf-8")
    assert "paper=True" in src and "paper=False" not in src and "paper=paper" not in src
    for word in ("BASE_URL", "base_url", "api.alpaca.markets"):
        assert word not in src, word
    assert not re.search(r"\blive\b", src, re.IGNORECASE)
    ap = cli._parser()
    opts = {o for a in ap._actions for o in a.option_strings}
    for sub in ap._subparsers._group_actions[0].choices.values():
        opts |= {o for a in sub._actions for o in a.option_strings}
    assert not {o for o in opts if re.search(r"paper|live|base|url|endpoint|key|secret|account", o)}, opts


def test_the_broker_is_built_with_paper_true_and_the_configs_broker_name(monkeypatch, tmp_path):
    seen = {}

    class Rec:
        def __init__(self, *a, **k):
            seen["args"], seen["kw"] = a, k
    monkeypatch.setattr(cli, "AlpacaPaperBroker", Rec)
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    cli.default_broker(led, LIMITS, CFG, tmp_path / "STOP")
    assert seen["kw"]["paper"] is True and seen["kw"]["broker_name"] == "alpaca_paper_dt"
    assert "client" not in seen["kw"] and seen["args"][0] is led and seen["args"][2] == CFG.pot_usd


@pytest.mark.parametrize("flag", [["--paper", "false"], ["--live"], ["--base-url", "https://api.alpaca.markets"],
                                  ["--account", "x"]])
def test_there_is_no_flag_for_a_live_account(world, flag):
    code, out = world.run("buy", "--decision", str(world.decision()), *flag)
    assert code == 2 and "error" in out and world.client.submitted == [] and world.built == 0


def test_the_default_ledger_is_in_a_git_ignored_folder():
    rel = cli.DEFAULT_LEDGER.relative_to(ROOT)
    r = subprocess.run(["git", "check-ignore", "-q", str(rel)], cwd=ROOT, capture_output=True)
    assert r.returncode == 0, rel
    assert (rel.parent / (rel.name + ".head")).as_posix() and subprocess.run(
        ["git", "check-ignore", "-q", str(rel) + ".head"], cwd=ROOT).returncode == 0


def test_importing_the_script_and_the_decision_module_does_not_import_alpaca_py():
    code = ("import sys; sys.path.insert(0, 'scripts'); import daytrade_order; "
            "from engine.daytrade import decision; assert 'alpaca' not in sys.modules")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


# ---- spec 42.4: a refusal over a number carries facts and the order's size ---------------------------------------------

def _facts(last):
    return {f["code"]: f for f in last["facts"]}


def test_a_zero_qty_refusal_carries_its_facts_and_the_order_size(world):
    from ledger_fields import drop_added_fields
    world.quote_answer = good_quote(bid=9.5, ask=20.0)
    code, out = world.buy(stop=9.00, target=30.0)                # $11 a share at risk, $10 allowed
    last = refused(code, out, world, "zero_qty")
    f = _facts(last)["zero_qty"]
    assert (f["limit_key"], f["limit"], f["unit"]) == ("risk_per_trade_pct", LIMITS["risk_per_trade_pct"], "usd")
    assert (f["cap"], f["measured"]) == (10.0, 11.0)
    assert last["order_size"] == {"symbol": "AAA", "side": "buy", "qty": 0, "est_price": 20.0, "notional_usd": 0.0}
    assert set(drop_added_fields({"kind": "refusal", "payload": last})["payload"]) == {
        "source", "broker", "command", "dry", "reasons", "codes", "decision"}


def test_a_position_cap_refusal_carries_its_facts(world):
    world.quote_answer = good_quote(bid=1199.9, ask=1200.0)
    code, out = world.buy(entry=1200.0, stop=1199.0, target=1240.0)
    last = refused(code, out, world, "position_cap")
    f = _facts(last)["position_cap"]
    assert (f["limit_key"], f["limit"], f["measured"]) == ("max_position_pct", 50, 1200.0)
    assert f["cap"] < 1200.0 and last["order_size"]["qty"] == 0


def test_a_cash_short_refusal_carries_its_facts(world):
    seed_trade(world, "dt-2026-12-10-1-x", sym="BBB", qty=99, px=20.0, stop=19.95, target=22.0)  # cash left: $20
    world.quote_answer = good_quote(bid=24.99, ask=25.0)
    code, out = world.buy(entry=25.0, stop=24.5, target=26.0)
    last = refused(code, out, world, "cash_short")
    f = _facts(last)["cash_short"]
    assert (f["limit_key"], f["limit"], f["measured"], f["unit"]) == (None, None, 25.0, "usd")
    assert f["cap"] < 25.0


def test_a_governor_refusal_carries_the_governors_facts_and_the_order_size(world, monkeypatch):
    monkeypatch.setattr(governor, "ALWAYS_BLOCKED", frozenset({"ZZZT"}))
    world.quote_answer = good_quote(bid=19.99, ask=20.0)
    code, out = world.buy(symbol="ZZZT")
    last = refused(code, out, world, "governor")
    assert "blocked_symbol" in _facts(last)
    assert last["order_size"]["symbol"] == "ZZZT" and last["order_size"]["side"] == "buy"
    assert last["order_size"]["qty"] >= 1 and last["order_size"]["est_price"] == 20.0
    assert last["order_size"]["notional_usd"] == last["order_size"]["qty"] * 20.0


def test_a_refusal_with_no_number_carries_no_facts(world):
    world.quote_answer = good_quote(bid=19.99, ask=20.0)
    code, out = world.buy(stop=20.5)
    last = refused(code, out, world, "bad_levels")
    assert "facts" not in last and "order_size" not in last


def test_a_sell_refused_by_the_governor_carries_facts_and_size(sw, monkeypatch):
    sw.hold()
    monkeypatch.setattr(governor, "ALWAYS_BLOCKED", frozenset({"AAA"}))
    code, out = sw.sell()
    last = sell_refused(code, out, sw, "governor")
    assert "blocked_symbol" in _facts(last)
    assert last["order_size"]["side"] == "sell" and last["order_size"]["symbol"] == "AAA"
    assert last["order_size"]["notional_usd"] == last["order_size"]["qty"] * last["order_size"]["est_price"]


def test_a_sent_order_is_unchanged_by_the_facts(world):
    code, out = world.buy()
    assert code == 0 and len(world.client.submitted) == 1
    assert not any(r["kind"] == "refusal" for r in world.records())
    assert all("facts" not in r["payload"] and "order_size" not in r["payload"] for r in world.records())

# ---- spec 42, chunk 42.9 (A9): hold add -----------------------------------------------------------------------------

def hold_args(sw, symbol="AAA", reason="Still above the opening range on rising volume; the stop stands."):
    return ["hold", "add", "--symbol", symbol, "--reason", reason, *sw.inputs()]


def hold_refused(code, out, sw, *codes):
    """A refused hold writes nothing: not a refusal record, not a note; nothing sent or cancelled."""
    assert code == 1 and out["outcome"] == "refused" and out["written"] is False and out["sent"] is False
    for c in codes:
        assert c in out["codes"], (c, out["codes"], out["reasons"])
    assert out["record_written"] is False and out["reasons"]
    sw.nothing_cancelled_or_sent()
    assert sw.built == 0


def holds(sw):
    return [r["payload"] for r in sw.records() if r["kind"] == "note" and r["payload"].get("msg") == "agent_hold"]


def test_hold_add_writes_one_note_and_nothing_else(sw):
    sw.hold()
    before = sw.records()
    code, out = sw.run(*hold_args(sw))
    assert code == 0 and out["outcome"] == "recorded" and out["written"] is True and out["sent"] is False
    assert (out["symbol"], out["qty_held"], out["holds_today"]) == ("AAA", 20, 1)
    new = sw.records()[len(before):]
    assert [r["kind"] for r in new] == ["note"]
    p = new[0]["payload"]
    assert p["msg"] == "agent_hold" and p["source"] == "daytrade_order" and p["broker"] == CFG.broker
    assert (p["symbol"], p["qty_held"]) == ("AAA", 20) and p["reason"].startswith("Still above")
    assert [i["kind"] for i in p["inputs"]] == ["bars", "quote"] and p["at"] == out["at"]
    assert sw.built == 0 and sw.acct.submitted == [] and sw.acct.cancelled == []


def test_a_hold_note_changes_nothing_the_pot_reads(sw):
    sw.hold()
    a = sw.pot()
    sw.run(*hold_args(sw))
    b = sw.pot()
    assert (a.cash, a.equity, a.positions, a.trades_today) == (b.cash, b.equity, b.positions, b.trades_today)


def test_the_old_ledger_helper_drops_the_hold_line(sw):
    from tests.ledger_fields import drop_added_fields
    sw.hold()
    base = [r for r in sw.records()]
    sw.run(*hold_args(sw))
    assert [r["payload"] for r in drop_added_fields(sw.records())] == [r["payload"] for r in base]


def test_a_hold_for_a_symbol_the_pot_does_not_hold_is_refused_and_writes_nothing(sw):
    sw.hold()
    n = len(sw.records())
    code, out = sw.run(*hold_args(sw, symbol="ZZZ"))
    hold_refused(code, out, sw, "not_held")
    assert len(sw.records()) == n


def test_a_hold_with_an_unreadable_ledger_is_refused_and_writes_nothing(sw):
    code, out = sw.run(*hold_args(sw))                     # no ledger file at all: an empty pot holds nothing
    hold_refused(code, out, sw, "not_held")
    assert not sw.ledger_path.exists()
    sw.hold()
    lines = sw.ledger_path.read_text(encoding="utf-8").splitlines()
    lines[0] = lines[0].replace("AAA", "AAB")              # break the hash chain
    sw.ledger_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    before = sw.ledger_path.read_bytes()
    code, out = sw.run(*hold_args(sw))
    hold_refused(code, out, sw, "ledger_unreadable")
    assert sw.ledger_path.read_bytes() == before


def test_a_second_hold_inside_the_gap_is_refused_and_one_after_it_is_written(sw):
    sw.hold()
    assert sw.run(*hold_args(sw))[0] == 0
    n = len(sw.records())
    code, out = sw.run(*hold_args(sw), tick=60 * (CFG.hold_gap_minutes - 1))
    hold_refused(code, out, sw, "hold_gap")
    assert len(sw.records()) == n
    code, out = sw.run(*hold_args(sw), tick=120)
    assert code == 0 and out["holds_today"] == 2 and len(holds(sw)) == 2


def test_the_gap_is_per_symbol(sw):
    sw.hold("AAA", n=1)
    sw.hold("BBB", n=2, stop=19.5)
    assert sw.run(*hold_args(sw, "AAA"))[0] == 0
    assert sw.run(*hold_args(sw, "BBB"))[0] == 0


def test_the_cap_refuses_the_next_note(sw, monkeypatch):
    sw.hold()
    cfg = dtconfig.load()
    import yaml
    raw = yaml.safe_load((ROOT / "config" / "daytrade.yaml").read_text(encoding="utf-8"))
    raw.update(hold_notes_per_session=2, hold_gap_minutes=1)
    p = sw.tmp / "dt.yaml"
    p.write_text(yaml.safe_dump(raw), encoding="utf-8")
    sw.deps.config_path = p
    assert sw.run(*hold_args(sw), tick=10)[0] == 0
    assert sw.run(*hold_args(sw), tick=90)[0] == 0
    n = len(sw.records())
    code, out = sw.run(*hold_args(sw), tick=90)
    hold_refused(code, out, sw, "hold_cap")
    assert len(sw.records()) == n and cfg.hold_notes_per_session == 12
    assert ledger_mod.Ledger(sw.ledger_path).verify()


def test_from_the_flat_by_time_on_a_hold_is_refused(sw):
    sw.hold()
    sw.clock.at(15, 50)
    sw.clock_answer = open_clock()
    code, out = sw.run(*hold_args(sw), tick=1)
    hold_refused(code, out, sw, "flatten_hold")
    sw.clock.at(12, 50)                                     # an early close day: flat-by is 12:50
    sw.clock_answer = open_clock("13:00")
    code, out = sw.run(*hold_args(sw), tick=1)
    hold_refused(code, out, sw, "flatten_hold")


def test_a_closed_or_unreadable_market_refuses_a_hold(sw):
    sw.hold()
    sw.clock_answer = {**open_clock(), "is_open": False}
    hold_refused(*sw.run(*hold_args(sw)), sw, "market_closed")
    sw.clock_answer = RuntimeError("down")
    hold_refused(*sw.run(*hold_args(sw)), sw, "market_closed")


@pytest.mark.parametrize("args,needle", [
    (["--reason", "   "], "reason"),
    (["--reason", "x" * 2001], "reason"),
])
def test_an_empty_or_long_reason_is_refused(sw, args, needle):
    sw.hold()
    code, out = sw.run("hold", "add", "--symbol", "AAA", *args, *sw.inputs())
    hold_refused(code, out, sw, "decision_invalid")
    assert any(needle in r for r in out["reasons"])


def test_a_hold_without_an_input_or_with_a_bad_kind_is_refused(sw):
    sw.hold()
    hold_refused(*sw.run("hold", "add", "--symbol", "AAA", "--reason", "keeping it"), sw, "decision_invalid")
    t = (sw.clock.t - timedelta(minutes=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    hold_refused(*sw.run("hold", "add", "--symbol", "AAA", "--reason", "keeping it", "--input", "tea", "x", t),
                 sw, "decision_invalid")


def test_a_hold_never_builds_a_broker_even_when_one_would_fail(sw):
    sw.hold()
    sw.broker_boom = AssertionError("a hold builds no broker")
    code, out = sw.run(*hold_args(sw))
    assert code == 0 and sw.built == 0


def test_a_hold_with_an_unreadable_config_is_refused(sw):
    sw.hold()
    sw.deps.config_path = sw.tmp / "missing.yaml"
    hold_refused(*sw.run(*hold_args(sw)), sw, "config_unreadable")


def test_a_ledger_that_cannot_be_written_refuses_the_hold(sw, monkeypatch):
    sw.hold()
    monkeypatch.setattr(cli, "_write", lambda *a, **k: False)
    hold_refused(*sw.run(*hold_args(sw)), sw, "ledger_write_failed")


def test_the_hold_keys_are_in_the_config_and_must_be_positive_whole_numbers(tmp_path):
    import yaml
    c = dtconfig.load()
    assert (c.hold_gap_minutes, c.hold_notes_per_session) == (30, 12)
    raw = yaml.safe_load((ROOT / "config" / "daytrade.yaml").read_text(encoding="utf-8"))
    for k, bad_value in (("hold_gap_minutes", 0), ("hold_notes_per_session", 1.5), ("hold_gap_minutes", True)):
        r = dict(raw)
        r[k] = bad_value
        p = tmp_path / "c.yaml"
        p.write_text(yaml.safe_dump(r), encoding="utf-8")
        with pytest.raises(dtconfig.DayTradeConfigError):
            dtconfig.load(p)


def test_hold_add_leaves_the_order_path_alone(sw):
    """sell still sends exactly what it did: a hold note before it changes neither the request nor the result."""
    sw.hold()
    sw.run(*hold_args(sw))
    code, out = sw.sell()
    assert code == 0 and out["outcome"] == "sold" and len(sw.acct.submitted) == 1
