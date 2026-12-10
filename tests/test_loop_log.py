import datetime as dt
import json
import os

import pytest
import yaml

from engine import loop_log as ll
from engine import paper_rules as pr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOLD = {"symbol": "QQQ", "strategy": "buyhold"}
VOL = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
WEEKLY = {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}
KEPT = {"date": "2026-12-04", "action": "kept", "rule_before": VOL, "rule_after": VOL,
        "reason": "two forward days, nothing to act on", "forward_days": 2, "attempt_count": 31}
CHANGED = {"date": "2026-12-07", "action": "changed", "rule_before": VOL, "rule_after": WEEKLY,
           "reason": "weekly trend led on every forward day", "forward_days": 3, "attempt_count": 32}


def refused(field, fn, *args):
    with pytest.raises(ll.LoopLogError) as e:
        fn(*args)
    assert e.value.field == field and str(e.value).startswith(f"{field}: "), str(e.value)
    return str(e.value)


# --- the line format

def test_append_then_read_round_trip(tmp_path):
    p = tmp_path / "log" / "decisions.jsonl"          # the folder does not exist yet
    assert ll.append(p, KEPT) == KEPT
    assert ll.append(p, CHANGED) == CHANGED
    assert ll.read(p) == [KEPT, CHANGED]
    assert set(KEPT) == set(ll.FIELDS)


def test_append_writes_one_utf8_line_ending_in_a_newline(tmp_path):
    p = tmp_path / "d.jsonl"
    ll.append(p, {**KEPT, "reason": "kept: écart trop petit"})
    ll.append(p, CHANGED)
    raw = p.read_bytes()
    assert raw.count(b"\n") == 2 and raw.endswith(b"\n") and b"\r" not in raw
    first = raw.split(b"\n")[0].decode("utf-8")
    assert "écart" in first                           # UTF-8, not \u escapes
    assert list(json.loads(first)) == list(ll.FIELDS)  # fixed field order
    assert json.loads(first)["date"] == "2026-12-04"  # dates are ISO strings


def test_missing_file_reads_as_empty(tmp_path):
    assert ll.read(tmp_path / "nope.jsonl") == []


def test_the_repo_rules_file_can_be_logged(tmp_path):
    cur = pr.load(os.path.join(ROOT, "config", "paper_rules.yaml"))      # has set_on (a date), set_by, reason
    cands = yaml.safe_load(open(os.path.join(ROOT, "config", "candidates.yaml")))
    other = next(c for c in cands if ll.rule_key(c) != ll.rule_key(cur))
    p = tmp_path / "d.jsonl"
    got = ll.append(p, {**CHANGED, "date": dt.date(2026, 12, 7), "rule_before": cur, "rule_after": other})
    assert got["date"] == "2026-12-07"
    assert got["rule_before"] == {k: v for k, v in cur.items() if k not in ("set_on", "set_by", "reason")}
    assert ll.read(p) == [got]


# --- rules: trading keys only, and the key that matches a forward file's results[].rule

def test_trading_rule_drops_who_when_why():
    full = {**VOL, "set_on": dt.date(2026, 12, 4), "set_by": "claude", "reason": "x"}
    assert ll.trading_rule(full) == VOL
    assert ll.trading_rule(VOL) == VOL
    assert set(ll.RULE_KEYS) == pr.KEYS - {"set_on", "set_by", "reason"}


def test_rule_key_is_order_independent_and_number_tolerant():
    k = ll.rule_key(VOL)
    assert k == ll.rule_key({"vol_target": 0.150, "strategy": "buyhold", "symbol": "QQQ"})
    assert k == ll.rule_key({**VOL, "set_on": dt.date(2026, 12, 4), "set_by": "claude", "reason": "x"})
    assert k == ll.rule_key(json.loads(json.dumps(VOL)))
    assert k == ll.rule_key({**HOLD, "vol_target": 0.1 + 0.05})          # 0.15000000000000002
    assert ll.rule_key({**HOLD, "vol_target": 1}) == ll.rule_key({**HOLD, "vol_target": 1.0})
    assert hash(k) == hash(ll.rule_key(dict(reversed(list(VOL.items())))))
    assert isinstance(k, str) and {k: 1}[ll.rule_key(VOL)] == 1          # usable as a dict key, and in JSON


def test_rule_key_tells_rules_apart():
    keys = [ll.rule_key(r) for r in (
        HOLD, VOL, {**HOLD, "vol_target": 0.151}, {**HOLD, "symbol": "SPY"}, WEEKLY, {**WEEKLY, "weeks": 27},
        {"symbol": "QQQ", "strategy": "trend"}, {"symbol": "QQQ", "strategy": "tsmom"},
        {"symbol": "QQQ", "strategy": "tsmom", "months": 10})]
    assert len(set(keys)) == len(keys)


def test_rule_key_fills_defaults_and_ignores_keys_the_strategy_does_not_read():
    # paper_rules.build runs these pairs as the same strategy, so they are the same rule
    assert ll.rule_key({"symbol": "QQQ", "strategy": "trend"}) == ll.rule_key(
        {"symbol": "QQQ", "strategy": "trend", "months": 10})
    assert ll.rule_key({"symbol": "QQQ", "strategy": "trend_weekly"}) == ll.rule_key(
        {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 40})
    assert ll.rule_key(HOLD) == ll.rule_key({**HOLD, "months": 5})


def test_rule_key_matches_a_forward_file_rule():
    # the shape scripts/forward_sim.py writes: results[].rule holds the trading keys only
    forward = json.loads(json.dumps({"results": [
        {"rule": {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}, "curve": [["2026-12-03", 2000.0]]},
        {"rule": {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}, "curve": [["2026-12-03", 2000.0]]}]}))
    curves = {ll.rule_key(r["rule"]): r["curve"] for r in forward["results"]}
    assert ll.rule_key(CHANGED["rule_before"]) in curves and ll.rule_key(CHANGED["rule_after"]) in curves
    assert ll.rule_key(HOLD) not in curves


@pytest.mark.parametrize("bad", [
    {**HOLD, "strategy": "yolo"}, {**HOLD, "symbol": "qqq"}, {**HOLD, "vol_target": 3}, {**HOLD, "out": "IEF"},
    {"symbol": "QQQ"}, [1], "QQQ hold", None])
def test_rule_key_refuses_a_bad_rule(bad):
    with pytest.raises(ll.LoopLogError):
        ll.rule_key(bad)


# --- a bad line is refused by field name

@pytest.mark.parametrize("field", ll.FIELDS)
def test_missing_field_refused(field):
    assert "missing" in refused(field, ll.check, {k: v for k, v in KEPT.items() if k != field})


def test_unknown_field_refused():
    with pytest.raises(ll.LoopLogError, match="unknown fields.*sharpe"):
        ll.check({**KEPT, "sharpe": 1.2})


@pytest.mark.parametrize("bad", [[KEPT], "kept", None, 3])
def test_a_line_must_be_an_object(bad):
    with pytest.raises(ll.LoopLogError, match="JSON object"):
        ll.check(bad)


@pytest.mark.parametrize("bad", ["2026-13-01", "2026-12-4", "20261204", "2026-12-04T09:00:00", "today", "", 20261204,
                                 None, dt.date(2026, 12, 4)])
def test_bad_date_refused(bad):
    refused("date", ll.check, {**KEPT, "date": bad})


@pytest.mark.parametrize("bad", ["keep", "KEPT", "", None, 1])
def test_bad_action_refused(bad):
    refused("action", ll.check, {**KEPT, "action": bad})


@pytest.mark.parametrize("field", ["rule_before", "rule_after"])
@pytest.mark.parametrize("bad", [
    {**HOLD, "strategy": "yolo"}, {**HOLD, "symbol": "btc/USD"}, {**HOLD, "symbol": "BTC/USD", "vol_target": 0.15}, {**HOLD, "vol_target": 0}, {**HOLD, "months": True},
    {**HOLD, "vol_target": float("nan")}, {"strategy": "buyhold"}, {**HOLD, "out": "IEF"}, "QQQ hold", None, [HOLD],
    {**HOLD, "set_on": "2026-12-04"}, {**HOLD, "reason": "x"}, {**HOLD, "set_by": "claude"}])
def test_bad_rule_refused_by_its_field(field, bad):
    refused(field, ll.check, {**CHANGED, field: bad})


def test_kept_needs_equal_rules_and_changed_needs_different_ones():
    refused("action", ll.check, {**KEPT, "rule_after": WEEKLY})
    refused("action", ll.check, {**CHANGED, "rule_after": VOL})
    # equal means equal by rule_key, not by spelling
    same = {"vol_target": 0.150, "strategy": "buyhold", "symbol": "QQQ", "months": 3}
    assert ll.check({**KEPT, "rule_after": same})
    refused("action", ll.check, {**CHANGED, "rule_after": same})


@pytest.mark.parametrize("bad", ["", "   ", "two\nlines", "carriage\rreturn", "half a pair \ud83d", None, 3,
                                 ["x"]])
def test_reason_is_one_non_empty_line(bad):
    refused("reason", ll.check, {**KEPT, "reason": bad})


@pytest.mark.parametrize("field", ["forward_days", "attempt_count"])
@pytest.mark.parametrize("bad", [-1, 1.0, 2.5, "3", True, False, None])
def test_counts_are_integers_from_zero(field, bad):
    refused(field, ll.check, {**KEPT, field: bad})
    assert ll.check({**KEPT, field: 0})


# --- a line is also checked against the line before it

def test_second_line_for_the_same_date_refused(tmp_path):
    p = tmp_path / "d.jsonl"
    ll.append(p, KEPT)
    assert "already" in refused("date", ll.append, p, {**CHANGED, "date": KEPT["date"]})
    assert ll.read(p) == [KEPT]


def test_dates_must_not_go_backwards(tmp_path):
    p = tmp_path / "d.jsonl"
    ll.append(p, CHANGED)
    assert "before" in refused("date", ll.append, p, KEPT)
    assert ll.read(p) == [CHANGED]


def test_attempt_count_never_decreases(tmp_path):
    p = tmp_path / "d.jsonl"
    ll.append(p, KEPT)
    refused("attempt_count", ll.append, p, {**CHANGED, "attempt_count": KEPT["attempt_count"] - 1})
    ll.append(p, {**CHANGED, "attempt_count": KEPT["attempt_count"]})      # the same count is fine
    assert len(ll.read(p)) == 2


def test_check_takes_the_previous_line():
    assert ll.check(CHANGED, prev=KEPT) == CHANGED
    refused("date", ll.check, KEPT, CHANGED)


# --- reading fails loudly, appending writes nothing unless everything is valid

def write(p, *lines):
    p.write_bytes("".join(lines).encode("utf-8"))
    return p


def line(d):
    return json.dumps(d) + "\n"


@pytest.mark.parametrize("bad,field", [
    ("{not json\n", None), ("\n", None), ("[1, 2]\n", None), (line({**KEPT, "date": "2026-12-08", "action": "held"}),
                                                              "action"),
    (line({**KEPT, "date": "2026-12-08", "forward_days": -1}), "forward_days"), (line(KEPT), "date")])
def test_corrupt_line_fails_reading_with_its_line_number(tmp_path, bad, field):
    p = write(tmp_path / "d.jsonl", line(KEPT), line(CHANGED), bad)
    with pytest.raises(ll.LoopLogError, match=r"^line 3: ") as e:
        ll.read(p)
    assert e.value.line == 3 and e.value.field == field
    before = p.read_bytes()
    with pytest.raises(ll.LoopLogError, match=r"^line 3: "):
        ll.append(p, {**KEPT, "date": "2026-12-09", "attempt_count": 40})
    assert p.read_bytes() == before


def test_corrupt_first_line_is_not_skipped(tmp_path):
    p = write(tmp_path / "d.jsonl", "garbage\n", line(KEPT))
    with pytest.raises(ll.LoopLogError, match=r"^line 1: "):
        ll.read(p)


def test_file_that_is_not_utf8_fails_reading(tmp_path):
    p = tmp_path / "d.jsonl"
    p.write_bytes(line(KEPT).encode("utf-8") + b'{"date": "\xff"}\n')
    with pytest.raises(ll.LoopLogError, match=r"^line 2: "):
        ll.read(p)


def test_file_without_a_final_newline(tmp_path):
    p = write(tmp_path / "d.jsonl", line(KEPT), line(CHANGED).rstrip("\n"))
    assert ll.read(p) == [KEPT, CHANGED]              # readable
    before = p.read_bytes()
    with pytest.raises(ll.LoopLogError, match="newline"):
        ll.append(p, {**KEPT, "date": "2026-12-08", "attempt_count": 40})  # but never glued onto
    assert p.read_bytes() == before


def test_crlf_file_reads(tmp_path):
    p = write(tmp_path / "d.jsonl", line(KEPT).replace("\n", "\r\n"), line(CHANGED).replace("\n", "\r\n"))
    assert ll.read(p) == [KEPT, CHANGED]


def test_bad_decision_writes_nothing(tmp_path):
    p = tmp_path / "log" / "d.jsonl"
    refused("reason", ll.append, p, {**KEPT, "reason": ""})
    assert not p.exists() and not p.parent.exists()
    ll.append(p, KEPT)
    before = p.read_bytes()
    refused("rule_after", ll.append, p, {**CHANGED, "rule_after": {**HOLD, "strategy": "yolo"}})
    assert p.read_bytes() == before


def test_append_does_not_change_its_argument(tmp_path):
    full = {**VOL, "set_on": dt.date(2026, 12, 4), "set_by": "claude", "reason": "x"}
    d = {**KEPT, "date": dt.date(2026, 12, 4), "rule_before": full, "rule_after": full}
    ll.append(tmp_path / "d.jsonl", d)
    assert d["date"] == dt.date(2026, 12, 4) and d["rule_before"] is full and "set_on" in full


def test_a7_a_stored_rule_with_an_unread_key_still_reads_and_keys_as_before():
    for rule, plain in (({**HOLD, "months": 10}, HOLD), ({"symbol": "QQQ", "strategy": "trend", "weeks": 26},
                                                        {"symbol": "QQQ", "strategy": "trend"}),
                        ({"symbol": "QQQ", "strategy": "trend_weekly", "months": 6, "regimes": ["up-calm"]},
                         {"symbol": "QQQ", "strategy": "trend_weekly"})):
        assert ll.rule_key(rule) == ll.rule_key(plain)
        assert ll.rule_key({**rule, "set_on": dt.date(2026, 12, 4), "reason": "x"}) == ll.rule_key(plain)
    assert ll.rule_key({**HOLD, "months": 10}) == "QQQ hold"
    with pytest.raises(ll.LoopLogError):
        ll.rule_key({**HOLD, "bogus": 1})                      # a key no strategy has is still refused


def test_a7_a_decision_line_with_an_unread_key_still_checks():
    d = {"date": "2026-12-05", "action": "kept", "rule_before": {**HOLD, "weeks": 26}, "rule_after": HOLD,
         "reason": "r", "forward_days": 1, "attempt_count": 0}
    assert ll.check(d) is d


def test_20_5_a_crypto_pair_is_a_valid_decision_rule():
    pair = {"symbol": "BTC/USD", "strategy": "trend_weekly", "weeks": 26}
    assert ll.check({**KEPT, "rule_before": pair, "rule_after": pair})
    assert ll.rule_key(pair)


# ---- 25.12: the New York date and the last US session before a date ---------------------------------

def test_today_ny_is_the_new_york_calendar_date_of_the_clock():
    utc = dt.timezone.utc
    assert ll.today_ny(dt.datetime(2026, 12, 10, 2, 0, tzinfo=utc)) == "2026-12-09"      # 21:00 EST
    assert ll.today_ny(dt.datetime(2026, 12, 10, 5, 0, tzinfo=utc)) == "2026-12-10"      # 00:00 EST
    assert ll.today_ny(dt.datetime(2026, 7, 1, 3, 59, tzinfo=utc)) == "2026-06-30"       # 23:59 EDT
    assert ll.today_ny(dt.datetime(2026, 7, 1, 4, 0, tzinfo=utc)) == "2026-07-01"
    assert len(ll.today_ny()) == 10


def test_last_session_before_skips_weekends_and_holidays():
    assert ll.last_session_before("2026-12-14") == "2026-12-11"      # Monday: the Friday before
    assert ll.last_session_before("2026-12-11") == "2026-12-10"
    assert ll.last_session_before("2026-12-28") == "2026-12-24"      # Christmas Day, Friday the 25th, is closed
    assert ll.last_session_before("2027-01-04") == "2026-12-31"      # New Year's Day, Friday 2027-01-01, is closed
    with pytest.raises(ll.LoopLogError, match="date"):
        ll.last_session_before("2026-13-01")


# --- 31.6 (A14): a decision line may carry the loop's prediction

EXP = {"claim": "beats_benchmark", "horizon_sessions": 20, "confidence": 40}


def test_31_6_a14_a_kept_line_with_beats_benchmark_and_a_changed_line_with_beats_before_are_accepted(tmp_path):
    assert ll.check({**KEPT, "expected": EXP}) == {**KEPT, "expected": EXP}
    ch = {**CHANGED, "expected": {"claim": "beats_before", "horizon_sessions": 252, "confidence": 0}}
    assert ll.check(ch) == ch
    p = tmp_path / "d.jsonl"
    ll.append(p, {**KEPT, "expected": EXP})
    ll.append(p, CHANGED)
    got = ll.read(p)
    assert got[0]["expected"] == EXP and "expected" not in got[1]
    assert list(json.loads(p.read_text(encoding="utf-8").splitlines()[0]))[-1] == "expected"   # after the others


def test_31_6_a14_beats_before_on_a_kept_line_is_refused():
    msg = refused("expected", ll.check, {**KEPT, "expected": {**EXP, "claim": "beats_before"}})
    assert "beats_before" in msg


@pytest.mark.parametrize("h", [0, 253, -1, True, 20.0, "20", None])
def test_31_6_a14_a_bad_horizon_is_refused_by_name(h):
    refused("expected", ll.check, {**KEPT, "expected": {**EXP, "horizon_sessions": h}})


@pytest.mark.parametrize("c", [101, -1, True, 40.0, "40", None])
def test_31_6_a14_a_bad_confidence_is_refused_by_name(c):
    refused("expected", ll.check, {**KEPT, "expected": {**EXP, "confidence": c}})


@pytest.mark.parametrize("claim", ["wins", "", None, 1])
def test_31_6_a14_a_bad_claim_is_refused_by_name(claim):
    refused("expected", ll.check, {**KEPT, "expected": {**EXP, "claim": claim}})


def test_31_6_a14_a_missing_or_extra_key_or_a_non_object_is_refused_by_name():
    for k in EXP:
        refused("expected", ll.check, {**KEPT, "expected": {x: v for x, v in EXP.items() if x != k}})
    refused("expected", ll.check, {**KEPT, "expected": {**EXP, "why": "x"}})
    for bad in ("beats_before", [EXP], None, 3, True):
        refused("expected", ll.check, {**KEPT, "expected": bad})


def test_31_6_a14_a_refused_prediction_writes_nothing(tmp_path):
    p = tmp_path / "d.jsonl"
    refused("expected", ll.append, p, {**KEPT, "expected": {**EXP, "confidence": 101}})
    assert not p.exists()
