"""Spec 43, chunk 43.13 (A13): the options spread pot's day report, reconciled leg by leg, SPY beside.
Made-up ledgers, fake clients and a fake clock: no network, no keys, no order."""
import copy
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import engine.ledger as ledger_mod  # noqa: E402
import spread_report as sr  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.spreadtrade import config as sc  # noqa: E402

CFG = sc.load()
B = CFG.broker
CALL = "SPY|2027-01-15|call|717|722"
LONG, SHORT = "SPY270115C00717000", "SPY270115C00722000"
PUT = "SPY|2027-01-15|put|700|705"
PL, PS = "SPY270115P00700000", "SPY270115P00705000"
D1, D2 = "2026-12-14", "2026-12-15"
CID1, CID2, CID3 = "osp-2026-12-14-1-aaaaaaaa", "osp-2026-12-15-1-bbbbbbbb", "osp-2026-12-15-2-cccccccc"
NOW = datetime(2026, 12, 15, 22, 0, tzinfo=timezone.utc)       # 17:00 New York, 2026-12-15


@pytest.fixture(autouse=True)
def _forget_alpaca_py():
    """Other tests assert that alpaca-py is not loaded unless a client needs it: forget what a test here loaded."""
    before = set(sys.modules)
    yield
    for m in set(sys.modules) - before:
        if m == "alpaca" or m.startswith("alpaca."):
            del sys.modules[m]


class _Clock:
    now_value = NOW


class _FakeDT(datetime):
    @classmethod
    def now(cls, tz=None):
        return _Clock.now_value


@pytest.fixture
def at(monkeypatch):
    """set the ledger's clock: at("2026-12-14T15:00:00+00:00")"""
    monkeypatch.setattr(ledger_mod, "datetime", _FakeDT)

    def setter(ts):
        _Clock.now_value = datetime.fromisoformat(ts)
    return setter


def mk(led, setclock, ts, kind, **p):
    setclock(ts)
    p.setdefault("broker", B)
    if kind not in ("order", "fill", "refusal", "decision"):
        led.append("note", {"msg": kind, **p})
    else:
        led.append(kind, p)


def order(cid, unit, intent, qty, side, ls, ss, longsym, shortsym, **kw):
    und, exp, right = unit.split("|")[:3]
    p = dict(client_order_id=cid, intent=intent, unit=unit, underlying=und, expiry=exp, right=right,
             long_symbol=longsym, short_symbol=shortsym, long_strike=ls, short_strike=ss, qty=qty, net_side=side,
             limit_net=2.0, max_loss_usd=qty * 200.0, order_class="mleg",
             **({"target_net": 4, "stop_net": 1, "exit_by": "2027-01-14"} if intent == "open" else {}))
    p.update(kw)
    return p


def build_ledger(path, at):
    """Day 1: a debit call spread x2 opened and filled at 2.00, marked 2.10. Day 2: marked 2.50; a decision whose
    order (a credit put spread) is sent and not filled; a refusal."""
    led = Ledger(path)
    t1, t2 = "2026-12-14T15:00:00+00:00", "2026-12-15T15:00:00+00:00"
    mk(led, at, t1, "decision", client_order_id=CID1, unit=CALL, qty=2, max_loss_usd=400.0,
       decision={"kind": "debit", "limit_net": 2.0, "target_net": 4, "stop_net": 1, "exit_by": "2027-01-14",
                 "reason": "trend up"})
    mk(led, at, t1, "order", **order(CID1, CALL, "open", 2, "debit", 717, 722, LONG, SHORT))
    mk(led, at, "2026-12-14T15:01:00+00:00", "fill", client_order_id=CID1, intent="open", unit=CALL, qty=2,
       net_side="debit", net_price=2.0, long_price=3.0, short_price=1.0, fees_usd=1.3,
       filled_at="2026-12-14T15:01:00+00:00")
    mk(led, at, "2026-12-14T15:02:00+00:00", "order_final", client_order_id=CID1, status="filled")
    mk(led, at, "2026-12-14T19:20:00+00:00", "marks", at="2026-12-14T19:20:00+00:00", shadow={},
       units={CALL: {"value": 2.10, "long_mid": 3.1, "short_mid": 1.0, "basis": "quote"}})
    mk(led, at, "2026-12-15T14:30:00+00:00", "marks", at="2026-12-15T14:30:00+00:00", shadow={},
       units={CALL: {"value": 2.50, "long_mid": 3.5, "short_mid": 1.0, "basis": "quote"}})
    mk(led, at, t2, "decision", client_order_id=CID2, unit=PUT, qty=1, max_loss_usd=300.0,
       decision={"kind": "credit", "limit_net": 2.0, "reason": "range"})
    mk(led, at, t2, "order", **order(CID2, PUT, "open", 1, "credit", 700, 705, PL, PS, max_loss_usd=300.0))
    mk(led, at, "2026-12-15T16:00:00+00:00", "refusal", source="spread_order", command="open",
       codes=["quote_stale", "zero_qty"], reasons=["a", "b"], unit="QQQ|x", dry=False)
    mk(led, at, "2026-12-15T20:00:00+00:00", "order_final", client_order_id=CID2, status="canceled")
    return led


@pytest.fixture
def led_path(tmp_path, at):
    p = tmp_path / "ledger.jsonl"
    build_ledger(p, at)
    return p


def leg(sym, side, qty, filled, px=None, intent="buy_to_open"):
    return {"symbol": sym, "side": side, "position_intent": intent, "qty": str(qty), "filled_qty": str(filled),
            "filled_avg_price": None if px is None else str(px)}


def account(**over):
    """The account's osp- orders that match build_ledger."""
    o1 = {"client_order_id": CID1, "status": "filled", "qty": "2", "filled_qty": "2",
          "legs": [leg(LONG, "buy", 2, 2, 3.0), leg(SHORT, "sell", 2, 2, 1.0, "sell_to_open")]}
    o2 = {"client_order_id": CID2, "status": "canceled", "qty": "1", "filled_qty": "0",
          "legs": [leg(PL, "buy", 1, 0, None), leg(PS, "sell", 1, 0, None, "sell_to_open")]}
    orders = {CID1: o1, CID2: o2}
    orders.update(over)
    return [v for v in orders.values() if v is not None]


SPY = {"2026-12-14": 600.0, "2026-12-15": 594.0}


class Run:
    def __init__(self, tmp_path, led_path, orders="default", spy=SPY, now=NOW, day=None, no_broker=False):
        self.out = tmp_path / "out"
        self.calls = []
        orders = account() if orders == "default" else orders

        def get_orders(since):
            self.calls.append(("orders", since))
            if isinstance(orders, Exception):
                raise orders
            return orders

        def get_spy(a, b):
            self.calls.append(("spy", a, b))
            if isinstance(spy, Exception):
                raise spy
            return spy

        deps = sr.Deps(now=lambda: now, spy_closes=get_spy, broker_orders=get_orders)
        argv = ["--ledger", str(led_path), "--out", str(self.out)] + (["--day", day] if day else []) \
            + (["--no-broker"] if no_broker else [])
        import io
        buf = io.StringIO()
        self.code = sr.main(argv, env={}, out=buf, deps=deps)
        self.res = json.loads(buf.getvalue())
        self.day = day or "2026-12-15"

    @property
    def rep(self):
        return json.loads((self.out / f"{self.day}.json").read_text())

    @property
    def md(self):
        return (self.out / f"{self.day}.md").read_text()


# ---- the day's figures ------------------------------------------------------------------------------------------------

def test_the_day_holds_decisions_orders_fills_refusals_units_pot_and_label(tmp_path, led_path):
    r = Run(tmp_path, led_path)
    assert r.code == 0 and r.res["ok"] and r.res["label"] == "paper" and r.res["reconciled"] is True
    rep = r.rep
    assert rep["day"] == "2026-12-15" and rep["start_date"] == D1 and "PAPER" in rep["label"]
    assert rep["broker"] == B
    assert [d["unit"] for d in rep["decisions"]] == [PUT] and rep["decisions"][0]["reason"] == "range"
    assert [(o["client_order_id"], o["status"]) for o in rep["orders"]] == [(CID2, "canceled")]
    assert rep["fills_count"] == 0 and rep["refusals_total"] == 1
    assert rep["refusals_by_code"] == {"quote_stale": 1, "zero_qty": 1}
    [u] = rep["units"]
    assert (u["unit"], u["qty"], u["kind"], u["entry_net"], u["mark"], u["mark_basis"]) == (CALL, 2, "debit", 2.0, 2.5,
                                                                                         "quote")
    assert u["long_mid"] == 3.5 and u["mark_at"].startswith("2026-12-15T14:30") and u["value_usd"] == 500.0
    assert u["target_net"] == 4 and u["stop_net"] == 1 and u["exit_by"] == "2027-01-14" and u["due"] == []
    p = rep["pot"]
    # cash 2000 - 400 - 1.30; equity adds the unit at its 2.50 mark (2 x 100 x 2.50)
    assert p["cash"] == 1598.7 and p["equity"] == 2098.7 and p["equity_basis"] == "marked"
    assert p["open_spread_risk_usd"] == 400.0 and p["free_cash"] == 1598.7 and not p["stale"]
    assert p["day_start_equity"] == 2018.7 and p["loss_today_usd"] == 0.0
    assert set(p["latches"]) == {"daily_loss_stop", "derisk", "halt"} and not any(p["latches"].values())


def test_the_first_day_shows_its_fill_and_the_day_before_is_not_mixed_in(tmp_path, led_path):
    r = Run(tmp_path, led_path, day=D1, now=NOW)
    rep = r.rep
    assert rep["fills_count"] == 1 and rep["fees_usd"] == 1.3 and rep["fills"][0]["net_price"] == 2.0
    assert [d["client_order_id"] for d in rep["decisions"]] == [CID1] and rep["refusals_total"] == 0
    assert rep["orders"][0]["status"] == "filled" and rep["start_date"] == D1
    assert rep["pot"]["equity"] == 2018.7             # marked 2.10 the first day, not the second day's 2.50
    assert not (r.out / "2026-12-15.json").exists()


def test_a_unit_never_marked_says_entry_and_a_stale_mark_is_flagged(tmp_path, at):
    p = tmp_path / "l.jsonl"
    led = Ledger(p)
    mk(led, at, "2026-12-15T15:00:00+00:00", "order", **order(CID1, CALL, "open", 1, "debit", 717, 722, LONG, SHORT))
    mk(led, at, "2026-12-15T15:01:00+00:00", "fill", client_order_id=CID1, intent="open", unit=CALL, qty=1,
       net_side="debit", net_price=2.0, long_price=3.0, short_price=1.0, fees_usd=0,
       filled_at="2026-12-15T15:01:00+00:00")
    r = Run(tmp_path, p, orders=[account()[0]])
    assert r.rep["units"][0]["mark_basis"] == "entry" and r.rep["units"][0]["mark"] is None
    mk(led, at, "2026-12-15T19:00:00+00:00", "marks", at="2026-12-15T19:00:00+00:00", shadow={},
       units={CALL: {"value": 2.2, "long_mid": 3.2, "short_mid": 1.0, "basis": "stale"}})
    r = Run(tmp_path, p, orders=[account()[0]])
    assert r.rep["units"][0]["mark_basis"] == "stale" and r.rep["pot"]["stale"] is True
    assert "STALE" in r.md


def test_a_due_unit_is_marked_due(tmp_path, led_path):
    r = Run(tmp_path, led_path, now=datetime(2027, 1, 14, 20, 0, tzinfo=timezone.utc), day="2027-01-14",
            orders=account(), spy={})
    assert "exit_by" in r.rep["units"][0]["due"] and "EXIT_BY" not in r.md and "DUE: exit_by" in r.md


# ---- the reconcile, leg by leg ------------------------------------------------------------------------------------------

def test_a_whole_account_reconciles_every_leg(tmp_path, led_path):
    r = Run(tmp_path, led_path)
    rc = r.rep["reconcile"]
    assert rc["checked"] and rc["reconciled"] and rc["differences"] == [] and rc["ledger_orders"] == 2
    assert {g["symbol"]: (g["ledger"], g["account"]) for g in rc["legs"]} == {LONG: ("2", "2"), SHORT: ("-2", "-2")}
    assert "RECONCILE MISMATCH" not in r.md and "every leg agrees" in r.md


def _o1():
    return copy.deepcopy(account()[0])


def _swap(fn):
    o = _o1()
    fn(o)
    return account(**{CID1: o})


MISMATCHES = {
    "missing_in_account": (account(**{CID1: None}), "missing_in_account"),
    "extra_in_account": (account(**{CID3: {"client_order_id": CID3, "status": "new", "qty": "1", "filled_qty": "0",
                                           "legs": [leg(LONG, "buy", 1, 0), leg(SHORT, "sell", 1, 0)]}}),
                         "extra_in_account"),
    "qty_mismatch": (_swap(lambda o: o.update(qty="3")), "qty_mismatch"),
    "filled_qty_mismatch": (_swap(lambda o: o.update(filled_qty="1")), "filled_qty_mismatch"),
    "legs_not_two": (_swap(lambda o: o.update(legs=o["legs"][:1])), "legs_not_two"),
    "leg_missing": (_swap(lambda o: o["legs"][1].update(symbol="SPY270115C00730000")), "leg_missing"),
    "leg_side_mismatch": (_swap(lambda o: o["legs"][0].update(side="sell")), "leg_side_mismatch"),
    "leg_filled_qty_mismatch": (_swap(lambda o: o["legs"][1].update(filled_qty="1")), "leg_filled_qty_mismatch"),
    "leg_price_mismatch": (_swap(lambda o: o["legs"][0].update(filled_avg_price="3.50")), "leg_price_mismatch"),
    "leg_qty_mismatch": (_swap(lambda o: o["legs"][0].update(qty="1")), "leg_qty_mismatch"),
}


@pytest.mark.parametrize("name", sorted(MISMATCHES))
def test_a_difference_is_shown_loudly_and_makes_the_exit_code_one(tmp_path, led_path, name):
    orders, code = MISMATCHES[name]
    r = Run(tmp_path, led_path, orders=orders)
    assert r.code == 1 and r.res["ok"] is False and "RECONCILE MISMATCH" in r.res["loud"]
    assert r.rep["reconciled"] is False
    assert code in {x["code"] for x in r.rep["reconcile"]["differences"]}
    assert r.md.startswith("# !!! RECONCILE MISMATCH") and code.upper() in r.md      # the first thing in the file
    assert (r.out / "2026-12-15.json").exists()                                         # still written


def test_a_leg_held_in_the_account_but_not_the_ledger_is_a_position_difference(tmp_path, led_path):
    extra = {CID3: {"client_order_id": CID3, "status": "filled", "qty": "1", "filled_qty": "1",
                    "legs": [leg(LONG, "buy", 1, 1, 3.0), leg(SHORT, "sell", 1, 1, 1.0)]}}
    r = Run(tmp_path, led_path, orders=account(**extra))
    codes = {x["code"] for x in r.rep["reconcile"]["differences"]}
    assert {"extra_in_account", "leg_position_mismatch"} <= codes and r.code == 1


def test_a_refused_order_and_a_send_alpaca_never_received_are_not_expected_in_the_account(tmp_path, at):
    p = tmp_path / "l.jsonl"
    led = Ledger(p)
    t = "2026-12-15T15:00:00+00:00"
    mk(led, at, t, "order", **order(CID2, PUT, "open", 1, "credit", 700, 705, PL, PS))
    mk(led, at, t, "refusal", client_order_id=CID2, source="broker", reasons=["no"], action="submit")
    mk(led, at, t, "order", **order(CID3, PUT, "open", 1, "credit", 700, 705, PL, PS))
    mk(led, at, t, "order_final", client_order_id=CID3, status="not_received")
    r = Run(tmp_path, p, orders=[])
    assert r.code == 0 and r.rep["reconcile"]["reconciled"] and r.rep["reconcile"]["ledger_orders"] == 0


def test_a_close_is_expected_with_the_legs_reversed(tmp_path, led_path, at):
    cid = "osp-2026-12-15-3-dddddddd"
    led = Ledger(led_path)
    mk(led, at, "2026-12-15T18:00:00+00:00", "order", **order(cid, CALL, "close", 2, "debit", 717, 722, LONG, SHORT))
    mk(led, at, "2026-12-15T18:01:00+00:00", "fill", client_order_id=cid, intent="close", unit=CALL, qty=2,
       net_side="debit", net_price=2.6, long_price=3.6, short_price=1.0, fees_usd=1.3,
       filled_at="2026-12-15T18:01:00+00:00")
    closing = {"client_order_id": cid, "status": "filled", "qty": "2", "filled_qty": "2",
               "legs": [leg(LONG, "sell", 2, 2, 3.6, "sell_to_close"), leg(SHORT, "buy", 2, 2, 1.0, "buy_to_close")]}
    r = Run(tmp_path, led_path, orders=account(**{cid: closing}))
    assert r.code == 0 and r.rep["units"] == [] and r.rep["reconcile"]["reconciled"]
    assert r.rep["reconcile"]["legs"] == []                  # flat in both
    wrong = dict(closing, legs=[leg(LONG, "buy", 2, 2, 3.6), leg(SHORT, "sell", 2, 2, 1.0)])
    r = Run(tmp_path, led_path, orders=account(**{cid: wrong}))
    assert r.code == 1 and "leg_side_mismatch" in {x["code"] for x in r.rep["reconcile"]["differences"]}


def test_orders_sent_after_the_day_are_neither_expected_nor_extra(tmp_path, led_path):
    r = Run(tmp_path, led_path, day=D1, orders=account(), now=NOW)
    assert r.code == 0                       # CID2 (day 2) is in the account but was sent "later": ignored
    codes = {x["code"] for x in r.rep["reconcile"]["differences"]}
    assert "extra_in_account" not in codes and "missing_in_account" not in codes


def test_no_broker_skips_the_account_and_exits_zero_and_a_failed_read_exits_one(tmp_path, led_path):
    r = Run(tmp_path, led_path, no_broker=True)
    assert r.code == 0 and r.rep["reconciled"] is None and not any(c[0] == "orders" for c in r.calls)
    assert "Account not read" in r.md
    r = Run(tmp_path, led_path, orders=RuntimeError("secret detail"))
    assert r.code == 1 and "ACCOUNT NOT READ" in r.res["loud"] and r.rep["warnings"] == ["account not read: RuntimeError"]
    assert "secret detail" not in json.dumps(r.res) and r.md.startswith("# !!! ACCOUNT NOT READ")


# ---- SPY beside the pot -----------------------------------------------------------------------------------------------------

def test_spy_is_held_on_the_pots_own_dates_beside_the_pot(tmp_path, led_path):
    r = Run(tmp_path, led_path)
    y = r.rep["spy"]
    assert y["available"] and y["start_date"] == D1 and y["end_date"] == "2026-12-15"
    assert [x["date"] for x in y["dates"]] == [D1, "2026-12-15"]
    assert y["dates"][0]["pot_equity"] == 2018.7 and y["dates"][1]["pot_equity"] == 2098.7
    assert y["dates"][1]["spy_held_usd"] == 1980.0 and y["spy_return_pct"] == -1.0
    assert y["pot_return_pct"] == pytest.approx(4.935, abs=1e-3) and y["spy_max_drawdown_pct"] == 1.0
    assert ("spy", date.fromisoformat(D1), date.fromisoformat("2026-12-15")) in r.calls
    assert "| 2026-12-15 | $2,098.70 | 594.0 | $1,980.00 |" in r.md
    s3 = r.rep["stage_3"]
    assert s3["return_at_least_spy"] is True and s3["drawdown_pass"] is True and s3["filled_orders_so_far"] == 1
    assert s3["filled_orders_needed"] == 30 and "not an edge test" in s3["note"]


def test_no_spy_closes_say_so_and_the_pot_curve_still_shows(tmp_path, led_path):
    r = Run(tmp_path, led_path, spy=RuntimeError("x"))
    assert r.code == 0 and r.rep["spy"]["available"] is False and r.rep["stage_3"]["drawdown_pass"] is None
    assert r.rep["warnings"] == ["spy closes not read: RuntimeError"] and "SPY closes not available" in r.md
    assert [x["date"] for x in r.rep["spy"]["dates"]] == [D1, "2026-12-15"]


# ---- failing closed, usage, determinism -----------------------------------------------------------------------------------------------

def test_a_broken_ledger_or_config_writes_nothing_and_exits_one(tmp_path, led_path):
    lines = led_path.read_text().splitlines()
    led_path.write_text("\n".join(lines[:2] + [lines[2].replace("2.0", "9.0")] + lines[3:]) + "\n")
    r = Run(tmp_path, led_path)
    assert r.code == 1 and r.res["error"] == "ledger_or_config_unreadable" and not r.out.exists()


def test_a_record_the_pot_cannot_read_fails_the_report(tmp_path, at):
    p = tmp_path / "l.jsonl"
    led = Ledger(p)
    mk(led, at, "2026-12-15T15:00:00+00:00", "fill", client_order_id=CID1, intent="open", unit=CALL, qty=1,
       net_side="debit", net_price=2.0, long_price=3.0, short_price=1.0, fees_usd=0,
       filled_at="2026-12-15T15:00:00+00:00")
    r = Run(tmp_path, p, orders=[])
    assert r.code == 1 and r.res["error"] == "report_failed" and not r.out.exists()


def test_usage_errors_exit_two_and_a_missing_ledger_is_a_fresh_pot(tmp_path):
    import io
    for argv in (["--bogus"], ["--day", "nope"], ["--day", "2999-01-01"]):
        buf = io.StringIO()
        assert sr.main(argv, env={}, out=buf, deps=sr.Deps(now=lambda: NOW)) == 2
    r = Run(tmp_path, tmp_path / "none.jsonl", orders=[], spy={})
    assert r.code == 0 and r.rep["pot"]["equity"] == 2000.0 and r.rep["units"] == [] and r.rep["start_date"] == "2026-12-15"


def test_the_same_ledger_gives_the_same_report_twice_and_the_ledger_is_not_changed(tmp_path, led_path):
    before = led_path.read_bytes(), Path(str(led_path) + ".head").read_bytes()
    a, b = Run(tmp_path, led_path), None
    ja = a.rep
    b = Run(tmp_path, led_path)
    jb = b.rep
    ja.pop("generated_at"), jb.pop("generated_at")
    assert ja == jb
    assert (led_path.read_bytes(), Path(str(led_path) + ".head").read_bytes()) == before


# ---- the script is read only and stands alone ------------------------------------------------------------------------------------------

def test_the_script_has_no_order_call_no_other_pot_and_no_alpaca_import_at_load():
    text = (ROOT / "scripts" / "spread_report.py").read_text(encoding="utf-8")
    for bad in ("submit", "place_order", "cancel_order", "replace_order", "close_position", "cancel_all",
                "engine.cryptotrade", "engine.daytrade", "engine.alpaca_adapter import AlpacaPaperBroker"):
        assert bad not in text, bad
    for line in text.splitlines():
        if re.match(r"\s*(import|from) alpaca|\s*from engine import alpaca_adapter", line):
            assert line.startswith("    "), line                 # indented: inside a lazy builder
    assert "paper=True" in text and "ALPACA_API" not in text


def test_the_real_account_reader_is_wrapped_to_orders_only():
    class Client:
        def get_orders(self, filter=None):
            return ["o"]

        def submit_order(self, *a):
            raise AssertionError("an order call")
    ro = sr._ReadOnlyOrders(Client())
    assert ro.get_orders(filter=1) == ["o"] and not hasattr(ro, "submit_order")
