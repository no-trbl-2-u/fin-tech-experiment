"""Spec 42, chunk 42.?osp-old-lines (A?osp-old-lines): old lines of the options pot's ledger stay valid.

tests/fixtures/spread/old_lines.jsonl holds each line the options scripts write today (decision, order, fill,
order_final, refusal, shadow_open, marks, close_request, assignment_seen, guard_run), written by scripts/spread_order.py
on the fake client of tests/test_spread_order.py and then hash-chained as the ledger does. Nothing here changes a writer.
"""
import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import spread_report as sr  # noqa: E402
import spread_whatif as wi  # noqa: E402
from engine import governor  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.spreadtrade import config as sconfig, pot as spot  # noqa: E402
from ledger_fields import ADDED_FIELDS, HOLD_MSG, drop_added_fields  # noqa: E402
from weekly import options_track as ot  # noqa: E402

FX = ROOT / "tests" / "fixtures" / "spread" / "old_lines.jsonl"
CFG = sconfig.load()
LIMITS = governor.load_limits(ROOT / "config" / "limits.yaml")
NOW = datetime(2026, 12, 18, 21, 0, tzinfo=timezone.utc)
DAY = datetime(2026, 12, 18).date()
SHAPES = [("decision", None), ("order", None), ("fill", None), ("refusal", None), ("note", "order_final"),
          ("note", "marks"), ("note", "shadow_open"), ("note", "close_request"), ("note", "assignment_seen"),
          ("note", "guard_run")]

NEW = {"refusal": {"facts": [{"code": "zero_qty", "rule": "r", "limit_key": None, "limit": None, "cap": 1.0,
                              "measured": 2.0, "unit": "usd"}],
                   "order_size": {"symbol": "U", "side": "open", "qty": 0, "est_price": 0.8, "notional_usd": 80.0}}}
CLOSE_WHY = {"kind": "target", "rule": "r", "at": "2026-12-18T15:30:00Z", "mark": 1.0, "target_net": 2.0,
             "stop_net": 0.4, "exit_by": "2027-01-14", "source": "session"}


def records():
    return [json.loads(x) for x in FX.read_text(encoding="utf-8").splitlines()]


def with_new_fields(recs):
    out = copy.deepcopy(recs)
    for r in out:
        p = r["payload"]
        if r["kind"] == "refusal":
            p.update(NEW["refusal"])
        elif r["kind"] == "note" and p.get("msg") == "close_request":
            p["why"] = dict(CLOSE_WHY)
    out.append({"seq": 99, "ts_utc": "2026-12-18T16:00:00+00:00", "kind": "note",
                "payload": {"msg": HOLD_MSG, "broker": CFG.broker, "unit": "SPY|2027-01-15|call|717|722"}}) 
    return out


def test_the_fixture_has_every_line_the_options_scripts_write_today():
    have = {(r["kind"], r["payload"].get("msg")) for r in records()}
    assert set(SHAPES) <= have


def test_old_lines_pass_verify():
    assert Ledger(FX).verify() == (True, None)


def test_the_old_refusals_and_close_request_have_none_of_the_added_fields():
    for r in records():
        p = r["payload"]
        assert "facts" not in p and "order_size" not in p and "why" not in p and p.get("msg") != HOLD_MSG


def test_the_pot_reads_old_lines():
    s = spot.compute(records(), CFG, NOW, limits=LIMITS)
    assert s.ok and s.halt_latched                       # the assignment_seen line halts, as it always did


def test_the_day_report_reads_old_lines():
    rep = sr.build_report(records(), CFG, DAY, {})
    assert rep["day"] == "2026-12-18" and rep["fills_count"] >= 1


def test_whatif_reads_old_lines():
    rep = wi.run(records(), CFG, LIMITS, NOW)
    assert rep["ideas"]["real"] == 1 and rep["ideas"]["shadow"] == 1


def test_the_weekly_options_reader_reads_old_lines():
    from datetime import timedelta
    start = datetime(2026, 12, 14, tzinfo=timezone.utc)
    fig = ot.figures(records(), CFG, start, start + timedelta(days=7), ["2026-12-17", "2026-12-18"])
    assert fig is not None


@pytest.mark.parametrize("read", [
    lambda r: spot.compute(r, CFG, NOW, limits=LIMITS),
    lambda r: json.dumps(sr.build_report(r, CFG, DAY, {}), sort_keys=True, default=str),
    lambda r: json.dumps(wi.run(r, CFG, LIMITS, NOW), sort_keys=True, default=str),
    lambda r: json.dumps(ot.figures(r, CFG, datetime(2026, 12, 14, tzinfo=timezone.utc),
                                    datetime(2026, 12, 21, tzinfo=timezone.utc), ["2026-12-17", "2026-12-18"]),
                         sort_keys=True, default=str)],
    ids=["pot", "report", "whatif", "weekly"])
def test_every_reader_ignores_the_added_fields(read):
    old = records()
    new = with_new_fields(old)
    assert new != old
    assert read(new) == read(old)


def test_the_helper_drops_the_options_fields_and_the_hold_and_nothing_else():
    old = records()
    assert drop_added_fields(with_new_fields(old)[:-1]) == old
    assert drop_added_fields(with_new_fields(old)) == old          # the agent_hold note is dropped from a list
    assert drop_added_fields(old) == old


def test_the_options_fields_are_in_the_one_list():
    names = {(k, m, f) for k, m, f, _ in ADDED_FIELDS}
    assert ("note", "close_request", "why") in names
    assert ("refusal", None, "facts") in names and ("refusal", None, "order_size") in names
