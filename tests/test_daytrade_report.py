"""Spec 35, chunk 35.8 (A12): the day's record reconciles the pot with the account.

Fake clients only: no network, no keys, nothing is ever sent to Alpaca. The ledgers are hand-chained files in the
adapter's own record shapes (tests/test_daytrade_ledger_contract.py guards those shapes against the real adapter);
the account is a fake client that answers `get_orders` and records every call it gets, so a test can prove the
report reads and nothing else. One test per acceptance sentence and one per kind of mismatch.
"""
import ast
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import ledger as ledger_mod  # noqa: E402
from engine.daytrade import config as dtconfig  # noqa: E402
from engine.daytrade import report  # noqa: E402
import daytrade_report as cli  # noqa: E402

UTC = timezone.utc
CFG = dtconfig.load()
BROKER = CFG.broker
DAILY_BROKER = "alpaca_paper"
DAY = "2026-12-10"                       # a Thursday, New York winter time (UTC-5): 14:40Z is 09:40
NOW = datetime(2026, 12, 10, 21, 30, tzinfo=UTC)         # 16:30 New York, after the close and the flatten
C1, C2, C3 = "dt-2026-12-10-1-aaaa", "dt-2026-12-10-2-bbbb", "dt-2026-12-10-3-cccc"
FLAT3 = "dt-2026-12-10-flat-cccc"
DAILY_COID = "11111111-2222-3333-4444-555555555555"


# ---- a ledger with timestamps we choose --------------------------------------------------------------------------------

def at(hhmm, day=DAY):
    return f"{day}T{hhmm}:00+00:00"


def write_ledger(path, recs, head=True):
    prev, lines = ledger_mod.GENESIS, []
    for i, (ts, kind, payload) in enumerate(recs, 1):
        r = {"seq": i, "ts_utc": ts, "kind": kind, "payload": payload, "prev_hash": prev}
        r["hash"] = ledger_mod._hash(r)
        prev = r["hash"]
        lines.append(ledger_mod._canonical(r))
    Path(path).write_text("".join(x + "\n" for x in lines), encoding="utf-8")
    if head and lines:
        ledger_mod._write_head(str(path), len(lines), prev)
    return str(path)


def decision(ts, coid, sym, qty, entry, stop, target):
    return (ts, "decision", {"broker": BROKER, "client_order_id": coid, "qty": qty,
                             "decision": {"symbol": sym, "entry": entry, "stop": stop, "target": target,
                                          "reason": f"{sym} broke out on volume", "written_at": ts,
                                          "inputs": [{"kind": "bars", "ref": "5Min", "time": ts}]}})


def bracket(ts, coid, sym, qty, px, stop, target):
    return (ts, "order", {"broker": BROKER, "client_order_id": coid, "sent_as": "bracket",
                          "order": {"symbol": sym, "side": "buy", "qty": qty, "est_price": px,
                                    "order_type": "market", "asset_class": "us_equity"},
                          "stop_price": stop, "target_price": target})


def flatten_order(ts, coid, sym, qty, px):
    return (ts, "order", {"broker": BROKER, "client_order_id": coid, "sent_as": "qty",
                          "order": {"symbol": sym, "side": "sell", "qty": qty, "est_price": px,
                                    "order_type": "market", "asset_class": "us_equity"}})


def fill(ts, coid, sym, side, qty, px, leg=None):
    p = {"broker": BROKER, "client_order_id": coid, "symbol": sym, "side": side, "qty": qty, "price": px,
         "order_id": "o-" + coid, "status": "filled"}
    if leg:
        p["leg"] = leg
    return (ts, "fill", p)


def refusal(ts, codes, **extra):
    return (ts, "refusal", {"source": "daytrade_order", "broker": BROKER, "command": "buy", "dry": False,
                            "reasons": [f"{c}: words" for c in codes], "codes": list(codes), **extra})


def good_day():
    """Three trades: a target exit (+20), a stop exit (-5) and a flatten (+3). Net +18."""
    return [
        refusal(at("14:20"), ["outside_entry_window"]),                                           # 09:20, before the window
        decision(at("14:40"), C1, "AAA", 20, 20.00, 19.50, 21.00),                                # 09:40
        bracket(at("14:40"), C1, "AAA", 20, 20.00, 19.50, 21.00),
        fill(at("14:40"), C1, "AAA", "buy", 20, 20.00),
        fill(at("15:30"), C1, "AAA", "sell", 20, 21.00, "take_profit"),                           # 10:30
        decision(at("16:00"), C2, "BBB", 25, 19.80, 19.60, 20.40),                                # 11:00
        bracket(at("16:00"), C2, "BBB", 25, 19.80, 19.60, 20.40),
        fill(at("16:00"), C2, "BBB", "buy", 25, 19.80),
        refusal(at("16:10"), ["quote_stale", "price_moved"]),                                     # 11:10
        fill(at("16:30"), C2, "BBB", "sell", 25, 19.60, "stop_loss"),                             # 11:30
        decision(at("18:00"), C3, "CCC", 10, 50.00, 49.00, 52.00),                                # 13:00
        bracket(at("18:00"), C3, "CCC", 10, 50.00, 49.00, 52.00),
        fill(at("18:00"), C3, "CCC", "buy", 10, 50.00),
        flatten_order(at("20:40"), FLAT3, "CCC", 10, 50.30),                                      # 15:40
        fill(at("20:40"), FLAT3, "CCC", "sell", 10, 50.30),
    ]


# ---- a fake account (read-only) ------------------------------------------------------------------------------------------

def order(coid, oid, side="buy", qty="20", filled="20", avg="20.00", status="filled", symbol="AAA", legs=None,
          submitted=None, filled_at=None, typ="market", role=None):
    return NS(id=oid, client_order_id=coid, status=NS(value=status), side=NS(value=side), qty=qty,
              filled_qty=filled, filled_avg_price=avg, symbol=symbol, legs=legs, group_id=None, group_role=role,
              type=typ, stop_price=None, limit_price=None, order_class="bracket" if legs else "simple",
              submitted_at=submitted or datetime.fromisoformat(at("14:40")),
              filled_at=filled_at if filled_at is not None else (datetime.fromisoformat(at("14:40")) if filled != "0" else None))


def legs(stop_filled=None, target_filled=None, qty="20", when="15:30", symbol="AAA"):
    t = datetime.fromisoformat(at(when))
    stop = order("leg-s-" + qty + str(stop_filled), "s-" + qty + str(stop_filled), "sell", qty,
                 qty if stop_filled else "0", stop_filled, "filled" if stop_filled else "canceled", symbol=symbol, typ="stop",
                 role="stop_loss", filled_at=t if stop_filled else None)
    tgt = order("leg-t-" + qty + str(target_filled), "t-" + qty + str(target_filled), "sell", qty,
                qty if target_filled else "0", target_filled, "filled" if target_filled else "canceled",
                symbol=symbol, typ="limit", role="take_profit", filled_at=t if target_filled else None)
    return [stop, tgt]


def good_account():
    return [
        order(C1, "a1", "buy", "20", "20", "20.00", symbol="AAA", legs=legs(target_filled="21.0", qty="20", when="15:30")),
        order(C2, "a2", "buy", "25", "25", "19.80", symbol="BBB", submitted=datetime.fromisoformat(at("16:00")),
              filled_at=datetime.fromisoformat(at("16:00")), legs=legs(stop_filled="19.6", qty="25", when="16:30", symbol="BBB")),
        order(C3, "a3", "buy", "10", "10", "50.00", symbol="CCC", submitted=datetime.fromisoformat(at("18:00")),
              filled_at=datetime.fromisoformat(at("18:00")), legs=legs(qty="10", symbol="CCC")),
        order(FLAT3, "a4", "sell", "10", "10", "50.30", symbol="CCC", submitted=datetime.fromisoformat(at("20:40")),
              filled_at=datetime.fromisoformat(at("20:40"))),
        order(DAILY_COID, "d1", "buy", "3", "3", "100.0", symbol="SPY", submitted=datetime.fromisoformat(at("23:43"))),
    ]


class Client:
    """A read-only fake of the trading client: it answers get_orders and records every call made to it."""

    def __init__(self, orders=None, boom=None):
        self.orders = list(orders if orders is not None else good_account())
        self.calls, self.boom = [], boom

    def get_orders(self, filter=None):
        self.calls.append(("get_orders", filter))
        if self.boom:
            raise self.boom
        return list(self.orders)

    def __getattr__(self, name):                  # any other method is recorded and fails: the report must not call it
        def called(*a, **k):
            self.calls.append((name, a, k))
            raise AssertionError(f"the report called client.{name}")
        if name.startswith("_"):
            raise AttributeError(name)
        return called


def daily_records(coid=DAILY_COID):
    return [(at("23:43"), "order", {"broker": DAILY_BROKER, "client_order_id": coid, "sent_as": "qty",
                                    "order": {"symbol": "SPY", "side": "buy", "qty": 3, "est_price": 100.0}})]


class World:
    def __init__(self, tmp_path, records=None, orders=None, daily=True):
        self.tmp = tmp_path
        self.ledger = write_ledger(tmp_path / "dt.jsonl", records if records is not None else good_day())
        self.daily = write_ledger(tmp_path / "daily.jsonl", daily_records()) if daily else str(tmp_path / "none.jsonl")
        self.out = tmp_path / "out"
        self.client = Client(orders)
        self.spy_calls = []

    def spy(self, day):
        self.spy_calls.append(day)
        return {"symbol": "SPY", "date": day, "open": 600.0, "close": 603.0, "return_pct": 0.5,
                "source": "fake daily bar"}

    def run(self, *extra, spy=True, now=NOW):
        deps = cli.Deps(now=lambda: now, client=self.client, filter_builder=lambda **k: NS(**k),
                        spy=self.spy if spy is True else spy)
        argv = ["--ledger", self.ledger, "--daily-ledger", self.daily, "--out-dir", str(self.out),
                "--date", DAY, *extra]
        import io
        buf = io.StringIO()
        code = cli.main(argv, env={}, out=buf, deps=deps)
        return code, json.loads(buf.getvalue())

    def record(self):
        return json.loads((self.out / f"{DAY}.json").read_text(encoding="utf-8"))

    def codes(self):
        return [m["code"] for m in self.record()["reconcile"]["mismatches"]]


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def mismatch(rec, code):
    return [m for m in rec["reconcile"]["mismatches"] if m["code"] == code]


# ---- A12: the record is written under results/daytrade/ ---------------------------------------------------------------

def test_the_default_folder_is_results_daytrade_and_the_record_is_json_and_markdown(world):
    assert cli.DEFAULT_OUT_DIR == ROOT / "results" / "daytrade"
    code, out = world.run()
    assert code == 0, out
    assert (world.out / f"{DAY}.json").is_file() and (world.out / f"{DAY}.md").is_file()
    assert out["json"].endswith(f"{DAY}.json") and out["markdown"].endswith(f"{DAY}.md")
    md = (world.out / f"{DAY}.md").read_text(encoding="utf-8")
    assert md.startswith("# Day-trading record") and DAY in md and len(md.splitlines()) < 120


def test_the_record_holds_each_decision_order_fill_and_refusal(world):
    world.run()
    rec = world.record()
    assert [d["client_order_id"] for d in rec["decisions"]] == [C1, C2, C3]
    assert rec["decisions"][0]["decision"]["reason"] == "AAA broke out on volume"
    assert [o["client_order_id"] for o in rec["orders"]] == [C1, C2, C3, FLAT3]
    assert [(o["side"], o["qty"], o["sent_as"]) for o in rec["orders"]][-1] == ("sell", 10, "qty")
    assert rec["orders"][0]["stop_price"] == 19.5 and rec["orders"][0]["target_price"] == 21.0
    assert [(f["symbol"], f["side"], f["qty"], f["price"]) for f in rec["fills"]][:2] == [
        ("AAA", "buy", 20, 20.0), ("AAA", "sell", 20, 21.0)]
    assert [r["codes"] for r in rec["refusals"]] == [["outside_entry_window"], ["quote_stale", "price_moved"]]


def test_the_record_says_it_is_paper_and_names_the_day_and_the_ledger_check(world):
    world.run()
    rec = world.record()
    assert rec["session_date"] == DAY and rec["paper_only"] is True and rec["broker"] == BROKER
    assert rec["ledger"]["verified"] is True and rec["ledger"]["records"] == len(good_day())
    assert rec["generated_at"] == "2026-12-10T21:30:00Z"


def test_a_record_of_another_day_is_not_in_this_days_record(tmp_path):
    other = [decision("2026-12-09T15:00:00+00:00", "dt-2026-12-09-1-zzzz", "ZZZ", 5, 10.0, 9.0, 12.0),
             refusal("2026-12-11T15:00:00+00:00", ["latch"])] + good_day()
    other.sort(key=lambda r: r[0])
    w = World(tmp_path, other)
    w.run()
    rec = w.record()
    assert [d["client_order_id"] for d in rec["decisions"]] == [C1, C2, C3]
    assert len(rec["refusals"]) == 2


# ---- A12: the pot's profit and loss, value and latches ------------------------------------------------------------------

def test_the_pots_profit_and_loss_value_and_trade_counts(world):
    world.run()
    rec = world.record()
    assert rec["pnl"]["realized_today"] == pytest.approx(18.0)
    assert rec["pnl"]["realized_total"] == pytest.approx(18.0)
    assert rec["pnl"]["realized_today_pct_of_pot"] == pytest.approx(0.9)
    assert rec["pot"]["equity"] == pytest.approx(2018.0) and rec["pot"]["cash"] == pytest.approx(2018.0)
    assert rec["pot"]["positions"] == []
    assert rec["trades"]["entries"] == 3 and rec["trades"]["exits"] == 3
    assert rec["trades"]["wins"] == 2 and rec["trades"]["losses"] == 1 and rec["trades"]["flat"] == 0
    assert rec["trades"]["win_rate"] == pytest.approx(2 / 3)
    assert sorted((t["leg"], round(t["pnl"], 2)) for t in rec["trades"]["closed"]) == [
        ("flatten", 3.0), ("stop", -5.0), ("target", 20.0)]


def test_the_latches_are_in_the_record(tmp_path):
    loss = [decision(at("14:40"), C1, "AAA", 20, 20.0, 19.5, 21.0), bracket(at("14:40"), C1, "AAA", 20, 20.0, 19.5, 21.0),
            fill(at("14:40"), C1, "AAA", "buy", 20, 20.0),
            fill(at("15:00"), C1, "AAA", "sell", 20, 17.0, "stop_loss")]          # -$60: 3% of the pot
    w = World(tmp_path, loss, orders=[order(C1, "a1", legs=legs(stop_filled="17.0")),
                                      order(DAILY_COID, "d1", symbol="SPY")])
    w.run()
    rec = w.record()
    assert rec["pot"]["latches"]["daily_loss_stop"] is True and rec["pot"]["latches"]["halt"] is False
    assert rec["pot"]["entries_blocked"] is True and "daily_loss_stop" in rec["pot"]["block_reasons"]
    assert {"halt", "daily_loss_stop", "derisk"} <= set(rec["pot"]["latches"])


def test_an_open_position_is_valued_and_listed_and_matches_the_accounts(tmp_path):
    recs = good_day()[:4]                                              # AAA bought, never exited
    recs = [r for r in recs if r[1] != "fill" or r[2].get("side") == "buy"]
    w = World(tmp_path, recs, orders=[order(C1, "a1", legs=legs()), order(DAILY_COID, "d1", symbol="SPY")])
    code, _ = w.run()
    rec = w.record()
    assert code == 0, rec["reconcile"]
    assert [(p["symbol"], p["qty"]) for p in rec["pot"]["positions"]] == [("AAA", 20)]
    assert rec["reconcile"]["account_positions"] == {"AAA": 20.0}


# ---- A12: SPY the same day ------------------------------------------------------------------------------------------------

def test_the_record_holds_spys_return_the_same_day(world):
    world.run()
    rec = world.record()
    assert world.spy_calls == [DAY]
    assert rec["spy"]["return_pct"] == 0.5 and rec["spy"]["available"] is True and rec["spy"]["date"] == DAY


def test_spy_failing_is_noted_and_does_not_fail_the_reconcile(world):
    def boom(day):
        raise TimeoutError("secret-looking text must not be echoed")
    code, out = world.run(spy=boom)
    rec = world.record()
    assert code == 0 and rec["spy"] == {"available": False, "date": DAY, "error_type": "TimeoutError"}
    assert "secret-looking" not in json.dumps(rec) + json.dumps(out)
    assert any("SPY" in w for w in rec["warnings"])


# ---- A12: the running count of fills and the half-hour counts -------------------------------------------------------------

def test_the_running_count_of_fills(world):
    world.run()
    rec = world.record()
    assert [f["n"] for f in rec["fills"]] == [1, 2, 3, 4, 5, 6] and rec["fill_count"] == 6
    assert [f["client_order_id"] for f in rec["fills"]][-1] == FLAT3


def test_counts_by_half_hour_of_the_new_york_session(world):
    world.run()
    rows = {r["slot"]: r for r in world.record()["by_half_hour"]["rows"]}
    assert list(rows)[:3] == ["09:30", "10:00", "10:30"] and "15:30" in rows and "outside_session" in rows
    assert [s for s in rows if s != "outside_session"] == [
        f"{h:02d}:{m:02d}" for h in range(9, 16) for m in (0, 30) if (h, m) >= (9, 30)]
    key = ("decisions", "orders", "trades", "fills", "refusals")
    got = {s: tuple(r[k] for k in key) for s, r in rows.items() if any(r[k] for k in key)}
    assert got == {"outside_session": (0, 0, 0, 0, 1),        # the 09:20 refusal
                   "09:30": (1, 1, 1, 1, 0),                  # 09:40 decision, order, entry fill
                   "10:30": (0, 0, 0, 1, 0),                  # 10:30 target fill
                   "11:00": (1, 1, 1, 1, 1),                  # 11:00 decision/order/fill, 11:10 refusal
                   "11:30": (0, 0, 0, 1, 0),                  # 11:30 stop fill
                   "13:00": (1, 1, 1, 1, 0),
                   "15:30": (0, 1, 0, 1, 0)}                  # 15:40 flatten sell: an order, not a new trade
    tot = world.record()["by_half_hour"]["totals"]
    assert tot == {"decisions": 3, "dry_runs": 0, "orders": 4, "trades": 3, "fills": 6, "refusals": 2,
                   "account_fills": 6}


@pytest.mark.parametrize("ts,slot", [
    ("2026-12-10T14:30:00+00:00", "09:30"), ("2026-12-10T14:59:59+00:00", "09:30"),
    ("2026-12-10T15:00:00+00:00", "10:00"), ("2026-12-10T20:59:59+00:00", "15:30"),
    ("2026-12-10T21:00:00+00:00", "outside_session"), ("2026-12-10T14:29:59+00:00", "outside_session"),
    ("2026-07-10T13:30:00+00:00", "09:30"), ("2026-07-10T19:59:59+00:00", "15:30"),   # summer time: UTC-4
    ("2026-07-10T20:00:00+00:00", "outside_session"),
])
def test_the_half_hour_slot_is_new_york_wall_clock_in_winter_and_summer(ts, slot):
    assert report.slot_of(datetime.fromisoformat(ts)) == slot


def test_an_early_close_day_counts_nothing_after_one_in_the_afternoon_as_a_slot_outside_the_session_rows(tmp_path):
    # the rows are the regular session's 13 slots; an event after 13:00 on a half day still lands in its clock slot
    assert report.slot_of(datetime(2026, 11, 27, 18, 30, tzinfo=UTC)) == "13:30"


def test_refusals_by_reason_code(world):
    world.run()
    rec = world.record()
    assert rec["refusals_by_code"] == {"outside_entry_window": 1, "quote_stale": 1, "price_moved": 1}


def test_an_adapter_refusal_without_codes_is_counted_under_its_source(tmp_path):
    recs = good_day() + [(at("20:50"), "refusal", {"source": "governor", "broker": BROKER, "reasons": ["x"],
                                                   "client_order_id": "dt-2026-12-10-9-zzzz"})]
    w = World(tmp_path, recs)
    w.run()
    assert w.record()["refusals_by_code"]["adapter:governor"] == 1


def test_a_dry_run_is_counted_apart_from_decisions_and_trades(tmp_path):
    dry = (at("14:50"), "note", {"msg": "dry_run", "broker": BROKER, "client_order_id": "dt-2026-12-10-4-dddd",
                                 "decision": {"symbol": "DDD"}})
    w = World(tmp_path, sorted(good_day() + [dry], key=lambda r: r[0]))
    w.run()
    rec = w.record()
    assert len(rec["dry_runs"]) == 1 and len(rec["decisions"]) == 3 and rec["trades"]["entries"] == 3
    assert rec["by_half_hour"]["totals"]["dry_runs"] == 1


def test_the_accounts_own_fill_times_are_counted_by_half_hour_too(world):
    world.run()
    rows = {r["slot"]: r for r in world.record()["by_half_hour"]["rows"]}
    assert rows["09:30"]["account_fills"] == 1 and rows["10:30"]["account_fills"] == 1
    assert rows["15:30"]["account_fills"] == 1 and rows["13:00"]["account_fills"] == 1


# ---- A12: the reconcile of the pot's ledger against the account ----------------------------------------------------------

def test_a_matching_day_reconciles_clean_and_exits_zero(world):
    code, out = world.run()
    rec = world.record()
    assert code == 0 and out["ok"] is True and rec["ok"] is True
    assert rec["reconcile"]["ok"] is True and rec["reconcile"]["mismatches"] == []
    assert rec["reconcile"]["checked"]["orders_in_ledger"] == 4 and rec["reconcile"]["checked"]["orders_in_account"] == 4
    assert rec["reconcile"]["checked"]["foreign_candidates"] == 1


def test_mismatch_ledger_order_not_in_account(tmp_path):
    w = World(tmp_path, orders=[o for o in good_account() if o.client_order_id != C2])
    code, out = w.run()
    rec = w.record()
    m = mismatch(rec, "ledger_order_not_in_account")
    assert code == 1 and out["ok"] is False and [x["client_order_id"] for x in m] == [C2]
    assert "ledger_order_not_in_account" in out["mismatch_codes"]


def test_a_refused_ledger_order_that_the_account_never_saw_is_not_a_mismatch(tmp_path):
    recs = good_day() + [decision(at("20:45"), "dt-2026-12-10-8-rrrr", "RRR", 5, 10.0, 9.0, 12.0),
                         bracket(at("20:45"), "dt-2026-12-10-8-rrrr", "RRR", 5, 10.0, 9.0, 12.0),
                         (at("20:45"), "refusal", {"source": "governor", "broker": BROKER, "reasons": ["x"],
                                                   "client_order_id": "dt-2026-12-10-8-rrrr"})]
    w = World(tmp_path, recs)
    code, _ = w.run()
    assert code == 0 and w.codes() == []


def test_mismatch_account_order_not_in_ledger(tmp_path):
    extra = order("dt-2026-12-10-7-xxxx", "a9", "buy", "5", "5", "10.00", symbol="XXX")
    w = World(tmp_path, orders=good_account() + [extra])
    code, _ = w.run()
    m = mismatch(w.record(), "account_order_not_in_ledger")
    assert code == 1 and [x["client_order_id"] for x in m] == ["dt-2026-12-10-7-xxxx"]


def test_mismatch_foreign_order_held_by_neither_ledger(tmp_path):
    extra = order("someone-elses-order", "f1", "buy", "1", "1", "5.00", symbol="QQQ",
                  submitted=datetime.fromisoformat(at("15:00")))
    w = World(tmp_path, orders=good_account() + [extra])
    code, _ = w.run()
    m = mismatch(w.record(), "foreign_order")
    assert code == 1 and [x["client_order_id"] for x in m] == ["someone-elses-order"]
    assert m[0]["symbol"] == "QQQ"


def test_a_daily_ledger_order_is_not_foreign(world):
    code, _ = world.run()
    assert code == 0 and mismatch(world.record(), "foreign_order") == []


def test_mismatch_daily_ledger_unreadable_when_there_is_an_order_to_place(tmp_path):
    w = World(tmp_path, daily=False)
    code, _ = w.run()
    m = mismatch(w.record(), "daily_ledger_unreadable")
    assert code == 1 and len(m) == 1 and DAILY_COID in m[0]["detail"]
    assert mismatch(w.record(), "foreign_order") == []                 # it cannot tell, so it does not guess


def test_crypto_pot_orders_alone_need_no_daily_ledger_and_are_not_foreign(tmp_path):
    # 2026-12-14 and 2026-12-15: the flatten run exited 1 with daily_ledger_unreadable over cdt- orders alone
    coins = [order("cdt-2026-12-10-1-aa011547", "c1", "buy", "0.02", "0.02", "45000.00", symbol="BTC/USD",
                   submitted=datetime.fromisoformat(at("15:00"))),
             order("cdt-2026-12-10-1-aa011547-stop", "c2", "sell", "0.02", "0.02", "44800.00", symbol="BTC/USD",
                   submitted=datetime.fromisoformat(at("15:30")))]
    w = World(tmp_path, orders=[o for o in good_account() if o.client_order_id != DAILY_COID] + coins, daily=False)
    code, _ = w.run()
    rec = w.record()
    assert code == 0 and rec["reconcile"]["mismatches"] == []
    assert rec["reconcile"]["checked"]["crypto_pot_orders"] == 2 and rec["reconcile"]["checked"]["foreign_candidates"] == 0


def test_a_missing_daily_ledger_is_fine_when_the_account_holds_no_other_order(tmp_path):
    w = World(tmp_path, orders=[o for o in good_account() if o.client_order_id != DAILY_COID], daily=False)
    code, _ = w.run()
    assert code == 0 and w.record()["reconcile"]["daily_ledger"]["read"] is False


def test_a_daily_ledger_that_fails_its_check_is_unreadable(tmp_path):
    w = World(tmp_path)
    p = Path(w.daily)
    p.write_text(p.read_text(encoding="utf-8").replace('"qty":3', '"qty":4'), encoding="utf-8")
    code, _ = w.run()
    assert code == 1 and mismatch(w.record(), "daily_ledger_unreadable")


def test_mismatch_buy_qty(tmp_path):
    acct = good_account()
    acct[0].filled_qty = "15"
    w = World(tmp_path, orders=acct)
    code, _ = w.run()
    m = mismatch(w.record(), "buy_qty_mismatch")
    assert code == 1 and [(x["client_order_id"], x["ledger"], x["account"]) for x in m] == [(C1, 20.0, 15.0)]


def test_mismatch_sell_qty(tmp_path):
    acct = good_account()
    acct[0].legs = legs(target_filled="21.0", qty="12")                # the account sold 12 of the 20
    w = World(tmp_path, orders=acct)
    code, _ = w.run()
    m = mismatch(w.record(), "sell_qty_mismatch")
    assert code == 1 and [(x["client_order_id"], x["ledger"], x["account"]) for x in m] == [(C1, 20.0, 12.0)]


def test_mismatch_buy_value(tmp_path):
    acct = good_account()
    acct[0].filled_avg_price = "20.10"                                 # 20 shares: $2.00 more than the ledger paid
    w = World(tmp_path, orders=acct)
    code, _ = w.run()
    m = mismatch(w.record(), "buy_value_mismatch")
    assert code == 1 and [x["client_order_id"] for x in m] == [C1] and m[0]["ledger"] == pytest.approx(400.0)
    assert m[0]["account"] == pytest.approx(402.0)


def test_mismatch_sell_value(tmp_path):
    acct = good_account()
    acct[3].filled_avg_price = "50.10"
    w = World(tmp_path, orders=acct)
    code, _ = w.run()
    assert code == 1 and [x["client_order_id"] for x in mismatch(w.record(), "sell_value_mismatch")] == [FLAT3]


def test_a_value_difference_inside_a_cent_is_not_a_mismatch(tmp_path):
    acct = good_account()
    acct[0].filled_avg_price = "20.0004"
    w = World(tmp_path, orders=acct)
    code, _ = w.run()
    assert code == 0 and w.codes() == []


def test_mismatch_fill_without_order(tmp_path):
    recs = good_day() + [fill(at("20:50"), "dt-2026-12-10-6-gone", "GGG", "buy", 3, 10.0)]
    w = World(tmp_path, recs)
    code, _ = w.run()
    assert code == 1 and [x["client_order_id"] for x in mismatch(w.record(), "fill_without_order")] == [
        "dt-2026-12-10-6-gone"]


def test_mismatch_order_without_decision(tmp_path):
    recs = [r for r in good_day() if not (r[1] == "decision" and r[2]["client_order_id"] == C2)]
    w = World(tmp_path, recs)
    code, _ = w.run()
    assert code == 1 and [x["client_order_id"] for x in mismatch(w.record(), "order_without_decision")] == [C2]


def test_a_flatten_sell_needs_no_decision(world):
    code, _ = world.run()
    assert code == 0 and mismatch(world.record(), "order_without_decision") == []


def test_mismatch_decision_without_order(tmp_path):
    recs = good_day() + [decision(at("20:50"), "dt-2026-12-10-5-lost", "LLL", 5, 10.0, 9.0, 12.0)]
    w = World(tmp_path, recs)
    code, _ = w.run()
    assert code == 1 and [x["client_order_id"] for x in mismatch(w.record(), "decision_without_order")] == [
        "dt-2026-12-10-5-lost"]


def test_mismatch_position_the_pot_holds_and_the_account_does_not(tmp_path):
    recs = good_day()[:4]
    recs = [r for r in recs if r[1] != "fill" or r[2].get("side") == "buy"]
    acct = [order(C1, "a1", "buy", "20", "20", "20.00", legs=legs(target_filled="21.0")),   # the account sold it
            order(DAILY_COID, "d1", symbol="SPY")]
    w = World(tmp_path, recs, orders=acct)
    code, _ = w.run()
    m = mismatch(w.record(), "position_mismatch")
    assert code == 1 and [(x["symbol"], x["ledger"], x["account"]) for x in m] == [("AAA", 20.0, 0.0)]


def test_mismatch_position_the_account_holds_and_the_pot_does_not(tmp_path):
    acct = good_account()
    acct[3] = order(FLAT3, "a4", "sell", "10", "0", None, status="canceled", symbol="CCC",
                    submitted=datetime.fromisoformat(at("20:40")), filled_at=None)       # the flatten sell never filled
    w = World(tmp_path, orders=acct)
    code, _ = w.run()
    rec = w.record()
    assert code == 1 and [(x["symbol"], x["ledger"], x["account"]) for x in mismatch(rec, "position_mismatch")] == [
        ("CCC", 0.0, 10.0)]
    assert mismatch(rec, "sell_qty_mismatch")                         # and the order itself differs


def test_mismatch_ledger_unverified_still_writes_the_record_and_exits_non_zero(tmp_path):
    w = World(tmp_path)
    p = Path(w.ledger)
    p.write_text(p.read_text(encoding="utf-8").replace('"qty":20,', '"qty":21,', 1), encoding="utf-8")
    code, out = w.run()
    rec = w.record()
    assert code == 1 and rec["ledger"]["verified"] is False and "ledger_unverified" in w.codes()
    assert rec["ok"] is False and out["ok"] is False


def test_a_cut_ledger_fails_its_head_check(tmp_path):
    w = World(tmp_path)
    p = Path(w.ledger)
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    p.write_text("".join(lines[:-2]), encoding="utf-8")
    code, _ = w.run()
    assert code == 1 and "ledger_unverified" in w.codes()


def test_mismatch_pot_unreadable_when_a_record_makes_no_sense(tmp_path):
    recs = good_day() + [fill(at("20:55"), "dt-2026-12-10-1-aaaa", "AAA", "sell", 999, 20.0, "stop_loss")]
    w = World(tmp_path, recs)
    code, _ = w.run()
    assert code == 1 and "pot_unreadable" in w.codes()


def test_mismatch_account_unreadable_when_the_account_cannot_be_read(tmp_path):
    w = World(tmp_path)
    w.client.boom = RuntimeError("HTTP 401 for key sk-very-secret-value")
    code, out = w.run()
    rec = w.record()
    assert code == 1 and "account_unreadable" in w.codes()
    assert rec["reconcile"]["account_read"] is False and rec["reconcile"]["error_type"] == "RuntimeError"
    assert "sk-very-secret-value" not in json.dumps(rec) + json.dumps(out) + (w.out / f"{DAY}.md").read_text()


def test_mismatch_account_unreadable_on_a_full_page_of_orders(tmp_path):
    many = [order(f"dt-2026-12-10-{i}-pad", f"p{i}", filled="0", avg=None, status="canceled") for i in range(500)]
    w = World(tmp_path, orders=many)
    code, _ = w.run()
    assert code == 1 and "account_unreadable" in w.codes()


def test_every_mismatch_is_named_in_the_markdown_and_the_exit_line(tmp_path):
    acct = good_account()
    acct[0].filled_qty = "15"
    w = World(tmp_path, orders=acct + [order("someone-elses-order", "f1", symbol="QQQ")])
    code, out = w.run()
    md = (w.out / f"{DAY}.md").read_text(encoding="utf-8")
    assert code == 1 and "NOT RECONCILED" in md
    for m in w.record()["reconcile"]["mismatches"]:
        assert m["code"] in md and (m["client_order_id"] or m["symbol"]) in md
    assert {"buy_qty_mismatch", "foreign_order", "position_mismatch"} <= set(out["mismatch_codes"])


def test_a_day_with_no_ledger_at_all_is_an_empty_clean_record(tmp_path):
    w = World(tmp_path, records=[], orders=[order(DAILY_COID, "d1", symbol="SPY")])
    Path(w.ledger).unlink(missing_ok=True)
    code, _ = w.run()
    rec = w.record()
    assert code == 0 and rec["decisions"] == [] and rec["fill_count"] == 0 and rec["pot"]["equity"] == 2000
    assert rec["by_half_hour"]["totals"]["orders"] == 0 and rec["trades"]["win_rate"] is None


# ---- read only, paper only, nothing sent --------------------------------------------------------------------------------------

def test_the_report_only_reads_the_account(world):
    code, _ = world.run()
    assert code == 0
    assert [c[0] for c in world.client.calls] == ["get_orders"]


def test_the_report_leaves_both_ledgers_byte_for_byte_alone(world):
    def digest():
        return [hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in
                (world.ledger, world.ledger + ".head", world.daily, world.daily + ".head")]
    before = digest()
    world.run()
    assert digest() == before


_ORDER_NAMES = {"submit", "submit_bracket", "submit_order", "sell_by_prefix", "cancel_by_id", "cancel_stale",
                "cancel_order_by_id", "cancel_orders", "close_position", "close_all_positions", "replace_order_by_id",
                "refresh_pending", "AlpacaPaperBroker", "BracketOrder", "MarketOrderRequest", "LimitOrderRequest",
                "StopOrderRequest", "StopLimitOrderRequest", "TrailingStopOrderRequest", "OrderRequest",
                "place_order", "exercise_options"}


def _used_names(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    hit = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute):
            hit.add(n.attr)
        elif isinstance(n, ast.Name):
            hit.add(n.id)
        elif isinstance(n, ast.alias):
            hit.add(n.name)
    return hit


def test_no_code_path_of_the_report_can_submit_or_cancel_an_order_or_write_a_ledger_record():
    for p in (ROOT / "scripts" / "daytrade_report.py", ROOT / "engine" / "daytrade" / "report.py"):
        assert not (_used_names(p) & _ORDER_NAMES), (p.name, sorted(_used_names(p) & _ORDER_NAMES))
        tree = ast.parse(p.read_text(encoding="utf-8"))
        writes = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                  and n.func.attr == "append" and "led" in ast.unparse(n.func.value).lower()]
        assert not writes, (p.name, "appends to something ledger-like at", writes)


def test_the_script_has_no_option_for_an_account_an_endpoint_a_key_or_live_trading():
    src = (ROOT / "scripts" / "daytrade_report.py").read_text(encoding="utf-8")
    assert "paper=True" in src and "paper=False" not in src and "paper=paper" not in src
    for word in ("BASE_URL", "base_url", "api.alpaca.markets"):
        assert word not in src, word
    assert not re.search(r"\blive\b", src, re.IGNORECASE)
    opts = {o for a in cli._parser()._actions for o in a.option_strings}
    assert not {o for o in opts if re.search(r"paper|live|base|url|endpoint|key|secret|account", o)}, opts


def test_importing_the_script_does_not_import_alpaca_py():
    code = ("import sys; sys.path.insert(0, 'scripts'); import daytrade_report; "
            "from engine.daytrade import report; assert 'alpaca' not in sys.modules")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_a_run_with_the_fake_client_never_puts_alpaca_py_in_sys_modules(world):
    world.run()
    assert not [m for m in sys.modules if m == "alpaca" or m.startswith("alpaca.")]


# ---- usage and errors ---------------------------------------------------------------------------------------------------------

def test_a_usage_error_exits_two_and_a_bad_date_is_a_usage_error(world):
    import io
    buf = io.StringIO()
    assert cli.main(["--date", "yesterday"], env={}, out=buf, deps=cli.Deps(now=lambda: NOW)) == 2
    assert "error" in json.loads(buf.getvalue())
    buf = io.StringIO()
    assert cli.main(["--live"], env={}, out=buf, deps=cli.Deps(now=lambda: NOW)) == 2


def test_an_unexpected_error_is_reported_by_type_only(world, monkeypatch):
    import io

    def boom(*a, **k):
        raise ValueError("sk-very-secret-value")
    monkeypatch.setattr(report, "build", boom)
    buf = io.StringIO()
    deps = cli.Deps(now=lambda: NOW, client=world.client, filter_builder=lambda **k: NS(**k), spy=world.spy)
    code = cli.main(["--ledger", world.ledger, "--daily-ledger", world.daily, "--out-dir", str(world.out),
                     "--date", DAY], env={}, out=buf, deps=deps)
    assert code == 2 and "sk-very-secret-value" not in buf.getvalue() and "ValueError" in buf.getvalue()


def test_the_date_defaults_to_today_in_new_york(world):
    import io
    buf = io.StringIO()
    deps = cli.Deps(now=lambda: datetime(2026, 12, 11, 3, 0, tzinfo=UTC), client=world.client,   # 22:00 on the 10th
                    filter_builder=lambda **k: NS(**k), spy=world.spy)
    code = cli.main(["--ledger", world.ledger, "--daily-ledger", world.daily, "--out-dir", str(world.out)],
                    env={}, out=buf, deps=deps)
    assert code == 0 and (world.out / f"{DAY}.json").is_file()


def test_running_twice_gives_the_same_record_apart_from_the_time_it_was_made(world):
    world.run()
    first = world.record()
    world.run(now=datetime(2026, 12, 10, 22, 0, tzinfo=UTC))
    second = world.record()
    for r in (first, second):
        r.pop("generated_at"), r["pot"].pop("as_of")
    assert first == second


def test_no_credential_shaped_text_is_written(world):
    world.run()
    text = (world.out / f"{DAY}.json").read_text() + (world.out / f"{DAY}.md").read_text()
    assert "dummy" not in text and not re.search(r"APCA|ALPACA_API|secret", text, re.IGNORECASE)


# ---- the report reads what the real adapter writes ---------------------------------------------------------------------------

def test_the_report_reads_a_ledger_the_real_adapter_wrote_and_reconciles_it_with_the_fake_account(tmp_path):
    import io
    import test_daytrade_ledger_contract as lc            # the contract test's helpers: real adapter, fake client
    br, c, path = lc.make(tmp_path)
    br._ledger.append("decision", {"broker": BROKER, "client_order_id": lc.COID, "qty": 20,       # the order script's record
                                   "decision": {"symbol": "AAA", "entry": 20.0, "stop": 19.5, "target": 21.0}})
    lc.send_bracket(br, path)
    lc.fill_entry(br, c, path)
    lc.fill_entry(br, c, path, stop_filled=19.50)         # the stop leg fills: -$10
    now = datetime.now(UTC)
    parent = c.orders[lc.COID]
    for o in [parent] + list(parent.legs):
        o.submitted_at, o.filled_at = now, now
    daily = write_ledger(tmp_path / "daily.jsonl", [])
    buf = io.StringIO()
    day = now.astimezone(report.NY).date().isoformat()
    deps = cli.Deps(now=lambda: now, client=NS(get_orders=lambda filter=None: [parent]),
                    filter_builder=lambda **k: NS(**k), spy=lambda d: {"symbol": "SPY", "return_pct": 0.1})
    code = cli.main(["--ledger", str(path), "--daily-ledger", daily, "--out-dir", str(tmp_path / "out"),
                     "--date", day], env={}, out=buf, deps=deps)
    rec = json.loads((tmp_path / "out" / f"{day}.json").read_text(encoding="utf-8"))
    assert code == 0, rec["reconcile"]["mismatches"]
    assert rec["pnl"]["realized_today"] == pytest.approx(-10.0) and rec["trades"]["losses"] == 1
    assert [f["leg"] for f in rec["fills"]] == [None, "stop_loss"] and rec["fill_count"] == 2
    assert rec["pot"]["positions"] == [] and rec["reconcile"]["account_positions"] == {}
