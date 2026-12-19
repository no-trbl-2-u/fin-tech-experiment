"""Spec 42, chunk 42.1 (A1): old ledger lines stay valid, and the helper drops the added fields.

The old lines are the hand-made, hash-chained fixtures of tests/fixtures/weekly/ (written before spec 42, ids and
amounts made up) plus one ETF decision line built here in the shape of daily_paper_run.write_decision. Nothing
here changes a ledger writer.
"""
import copy
import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import weekly_review as wr  # noqa: E402
from engine import slice as slicemod  # noqa: E402
from engine.cryptotrade import config as cconfig, pot as cpot  # noqa: E402
from engine.daytrade import config as dconfig, pot as dpot  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.spreadtrade import config as sconfig, pot as spot  # noqa: E402
from ledger_fields import ADDED_FIELDS, drop_added_fields  # noqa: E402

FX = ROOT / "tests" / "fixtures" / "weekly"
NOW = datetime(2026, 12, 11, 21, 0, tzinfo=timezone.utc)
NAMES = ("paper_ledger", "stock_ledger", "coin_ledger", "options_ledger")

NEW = {"refusal": {"facts": [{"code": "zero_qty", "rule": "r", "limit_key": None, "limit": None, "cap": None,
                              "measured": 1, "unit": "usd"}],
                   "order_size": {"symbol": "X", "side": "buy", "qty": 1, "est_price": 1.0, "notional_usd": 1.0}},
       "order": {"why": {"kind": "stop", "rule": "r", "at": None, "stop_price": None,
                         "parent_client_order_id": None, "source": "s"}}}


def records(name):
    return [json.loads(x) for x in (FX / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()]


def with_new_fields(recs):
    out = copy.deepcopy(recs)
    for r in out:
        r["payload"].update(NEW.get(r["kind"], {}))
    return out


@pytest.mark.parametrize("name", NAMES)
def test_old_lines_pass_verify(name):
    assert Ledger(FX / f"{name}.jsonl").verify() == (True, None)


def test_etf_decision_line_as_written_today_verifies_and_is_ignored_by_readers(tmp_path):
    led = Ledger(tmp_path / "paper.jsonl")
    led.append("decision", {"source": "daily_paper_run", "experiment": "e", "strategy": "QQQ hold + vol target 15%",
                            "symbol": "QQQ", "targets": {"QQQ": 0.5}, "rules": ["r"], "signal_date": "2026-12-10",
                            "dry_run": False, "intended_orders": [], "skipped_small": [], "broker": "alpaca_paper"})
    assert led.verify() == (True, None)
    assert slicemod.ledger_fills(list(led), broker=None) == (0.0, {}, {})


def test_pots_read_old_lines():
    s = dpot.compute(records("stock_ledger"), dconfig.load(), NOW)
    c = cpot.compute(records("coin_ledger"), cconfig.load(), NOW)
    o = spot.compute(records("options_ledger"), sconfig.load(), NOW)
    assert (s.ok, c.ok, o.ok) == (True, True, True)


def test_slice_reads_the_paper_ledger():
    cash, pos, _last = slicemod.ledger_fills(records("paper_ledger"))
    assert pos and cash < 0


def test_weekly_review_reads_old_lines(tmp_path):
    out = io.StringIO()
    code = wr.main(["--week", "2026-W50", "--out-dir", str(tmp_path / "o"),
                    "--paper-ledger", str(FX / "paper_ledger.jsonl"), "--decisions", str(FX / "decisions.jsonl"),
                    "--forward-dir", str(FX / "forward"), "--stock-ledger", str(FX / "stock_ledger.jsonl"),
                    "--coin-ledger", str(FX / "coin_ledger.jsonl"),
                    "--options-ledger", str(FX / "options_ledger.jsonl"),
                    "--actions-json", str(FX / "actions.json")], out=out)
    assert code == 0, out.getvalue()


@pytest.mark.parametrize("name,compute", [("stock_ledger", lambda r: dpot.compute(r, dconfig.load(), NOW)),
                                          ("coin_ledger", lambda r: cpot.compute(r, cconfig.load(), NOW)),
                                          ("options_ledger", lambda r: spot.compute(r, sconfig.load(), NOW))])
def test_readers_ignore_added_fields(name, compute):
    old = records(name)
    new = with_new_fields(old)
    assert new != old
    assert compute(new) == compute(old)


@pytest.mark.parametrize("name", NAMES)
def test_helper_drops_the_added_fields_and_nothing_else(name):
    old = records(name)
    assert drop_added_fields(with_new_fields(old)) == old
    assert drop_added_fields(old) == old                       # idempotent on old lines


def test_helper_does_not_mutate_and_takes_one_record():
    r = {"kind": "refusal", "payload": {"reasons": [], "facts": [1], "order_size": {}}}
    before = copy.deepcopy(r)
    assert drop_added_fields(r) == {"kind": "refusal", "payload": {"reasons": []}}
    assert r == before


def test_helper_knows_the_options_fields():
    close = {"kind": "note", "payload": {"msg": "close_request", "reason": "x", "why": {"kind": "stop"}}}
    other = {"kind": "note", "payload": {"msg": "marks", "why": "keep"}}
    hold = {"kind": "note", "payload": {"msg": "agent_hold", "unit": "U"}}
    ref = {"kind": "refusal", "payload": {"broker": "b", "facts": [], "order_size": {}, "codes": ["c"]}}
    out = drop_added_fields([close, other, hold, ref])
    assert out == [{"kind": "note", "payload": {"msg": "close_request", "reason": "x"}}, other,
                   {"kind": "refusal", "payload": {"broker": "b", "codes": ["c"]}}]


def test_inputs_is_dropped_from_the_etf_decision_only():
    etf = {"kind": "decision", "payload": {"broker": "alpaca_paper", "inputs": [1]}}
    opt = {"kind": "decision", "payload": {"broker": "alpaca_spread", "inputs": [1]}}
    assert drop_added_fields(etf)["payload"] == {"broker": "alpaca_paper"}
    assert drop_added_fields(opt) == opt


def test_the_field_list_is_one_table():
    assert all(len(row) == 4 for row in ADDED_FIELDS)
    assert len({(k, m, f) for k, m, f, _ in ADDED_FIELDS}) == len(ADDED_FIELDS)
