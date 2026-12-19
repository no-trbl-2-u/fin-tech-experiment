"""Spec 42, chunk 42.?osp-close-why (A?osp-close-why): a close_request (and the dry_run of a close) says why the
unit is closed, worked out by the script from the unit's due list, not from the session's text. Fake client, clock
and data as tests/test_spread_order.py; nothing is sent to Alpaca."""
import sys
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import spread_order as cli  # noqa: E402
from ledger_fields import drop_added_fields  # noqa: E402
from test_spread_order import SPY_KEY, clock, open_filled, w  # noqa: E402,F401

WHY_KEYS = {"kind", "rule", "at", "mark", "target_net", "stop_net", "exit_by", "source"}


def held(w, mark=None):
    key = open_filled(w)                      # debit unit: entry 0.80, target 2.0, stop 0.4, exit_by 2027-01-14
    if mark is not None:
        w.mark(key, mark)
    w.client.fills = [("1.50", "0.50")]
    return key


def why_of(w):
    (n,) = w.notes("close_request")
    return n["why"]


def test_a_close_at_the_target_says_target(w):
    key = held(w, 2.1)
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00", "--reason", "my own words")
    assert code == 0
    y = why_of(w)
    assert set(y) == WHY_KEYS and y["kind"] == "target" and y["source"] == "session"
    assert y["mark"] == 2.1 and y["target_net"] == 2.0 and y["stop_net"] == 0.4 and y["exit_by"] == "2027-01-14"
    assert y["at"] == w.clock.t.strftime("%Y-%m-%dT%H:%M:%SZ") and "2.1" in y["rule"] and "2.0" in y["rule"]
    assert w.notes("close_request")[0]["reason"] == "my own words"      # the text is unchanged


def test_a_close_at_the_stop_says_stop(w):
    key = held(w, 0.3)
    w.run("close", "--unit", key, "--limit-net", "0.30")
    assert why_of(w)["kind"] == "stop" and why_of(w)["mark"] == 0.3


def test_a_close_on_the_exit_by_day_says_exit_by(w):
    key = held(w, 1.0)
    w.clock.t = datetime(2027, 1, 14, 20, 0, tzinfo=timezone.utc)
    w.run("close", "--unit", key, "--limit-net", "1.00")
    assert why_of(w)["kind"] == "exit_by" and "2027-01-14" in why_of(w)["rule"]


def test_a_close_with_nothing_due_says_early(w):
    key = held(w, 1.0)
    w.run("close", "--unit", key, "--limit-net", "1.00", "--reason", "stop")      # the text says stop; the unit says no
    y = why_of(w)
    assert y["kind"] == "early" and y["mark"] == 1.0


def test_a_unit_with_no_mark_has_a_null_mark(w):
    key = held(w)
    w.run("close", "--unit", key, "--limit-net", "1.00")
    y = why_of(w)
    assert y["kind"] == "early" and y["mark"] is None


def test_the_kind_comes_from_the_due_list_not_the_text(w):
    key = held(w, 2.1)
    w.run("close", "--unit", key, "--limit-net", "1.00", "--reason", "guard: exit_by 2027-01-14 reached")
    assert why_of(w)["kind"] == "target"


def test_the_guard_source_and_an_exit_by_that_is_due(w):
    key = held(w, 2.1)                                          # the target is due too
    w.clock.t = datetime(2027, 1, 14, 20, 0, tzinfo=timezone.utc)
    w.run("close", "--unit", key, "--limit-net", "1.00", "--source", "guard")
    y = why_of(w)
    assert y["kind"] == "exit_by" and y["source"] == "guard"


def test_the_dry_run_of_a_close_carries_why_too(w):
    key = held(w, 2.1)
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00", "--dry")
    assert code == 0 and out["outcome"] == "dry_run"
    assert w.notes("dry_run")[-1]["why"]["kind"] == "target" and w.notes("close_request") == []


def test_an_open_has_no_why(w):
    open_filled(w)
    assert all("why" not in p for p in w.payloads("order") + w.payloads("decision"))
    assert w.notes("close_request") == []


def _ledger_of(tmp_path, clock_, name, with_why):
    from test_spread_order import World
    seq = iter(range(1, 100))
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(cli.uuid, "uuid4", lambda: uuid.UUID(int=next(seq)))
        if not with_why:
            mp.setattr(cli, "_close_why", lambda *a, **k: None)
        clock_.t = datetime(2026, 12, 17, 15, 30, tzinfo=timezone.utc)
        (tmp_path / name).mkdir()
        w = World(tmp_path / name, clock_)
        key = held(w, 2.1)
        w.run("close", "--unit", key, "--limit-net", "1.00", "--reason", "target")
    return w


def test_the_order_path_is_byte_equal_with_and_without_the_field(tmp_path, clock):
    before = _ledger_of(tmp_path, clock, "a", with_why=False)
    after = _ledger_of(tmp_path, clock, "b", with_why=True)
    assert before.client.submitted == after.client.submitted and len(after.client.submitted) == 2
    assert [r["kind"] for r in before.records()] == [r["kind"] for r in after.records()]
    strip = lambda recs: [{k: v for k, v in r.items() if k not in ("hash", "prev_hash")} for r in recs]  # noqa: E731
    assert strip(drop_added_fields(after.records())) == strip(before.records())
    assert any("why" in r["payload"] for r in after.records()) and not any("why" in r["payload"] for r in before.records())
