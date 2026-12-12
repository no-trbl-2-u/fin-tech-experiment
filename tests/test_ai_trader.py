"""The AI trader's decision file: the checker and the writer (plan/12, chunk 12.1, acceptance A1;
docs/specs/ai-trader.md).

Made-up rules, candidates and decision files in a temporary folder: no network, no git, no broker
call, no model call, no market data. Every session is on or after 2026-12-03, so nothing is in
the holdout.
"""
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from unittest import mock

import pytest

pytest.importorskip("exchange_calendars")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ai_decision as ad  # noqa: E402

from engine import ai_trader as at  # noqa: E402

RULES = "symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nset_by: claude\nreason: \"made up\"\n"
CANDS = "- {symbol: SPY, strategy: buyhold}\n- {symbol: IWM, strategy: trend_weekly, weeks: 26}\n"
ALLOWED = frozenset({"SPY", "QQQ", "IWM"})

MON = "2026-12-07"                   # a Monday; XNYS opens 09:30 New York = 14:30 UTC
OPEN = "2026-12-07T14:30:00Z"
BEFORE = "2026-12-07T14:29:00Z"      # one minute before the open
SATURDAY = "2026-12-05"
HOLIDAY = "2026-12-25"               # Christmas Day, a Friday
TARGETS = {"QQQ": 0.6, "SPY": 0.3}


def good(**over):
    d = {"session": MON, "written_at": BEFORE, "targets": dict(TARGETS), "reason": "made up"}
    d.update(over)
    return d


def refused(field, decision, symbols=ALLOWED, name=None, says=None):
    with pytest.raises(at.AITraderError) as e:
        at.check(decision, symbols, name)
    assert e.value.field == field and str(e.value).startswith(field + ": ")
    if says:
        assert says in str(e.value)
    return e.value


# ---- the checker --------------------------------------------------------------------------------

def test_check_accepts_a_good_decision_and_returns_it():
    d = good()
    assert at.check(d, ALLOWED, MON + ".json") is d
    assert at.check(good()) == good()                      # no allowed list: that one check is skipped


def test_check_accepts_all_cash_and_a_full_account():
    at.check(good(targets={}), ALLOWED)
    at.check(good(targets={"SPY": 1}), ALLOWED)
    at.check(good(targets={"SPY": 0.1, "QQQ": 0.2, "IWM": 0.7}), ALLOWED)   # floats: 1.0000000000000002


def test_error_is_a_value_error():
    assert issubclass(at.AITraderError, ValueError)


@pytest.mark.parametrize("bad", [None, [], "x", 3])
def test_check_refuses_what_is_not_an_object(bad):
    refused("decision", bad)


@pytest.mark.parametrize("field", ["session", "written_at", "targets", "reason"])
def test_check_refuses_a_missing_field_by_name(field):
    d = good()
    del d[field]
    refused(field, d, says="missing")


def test_check_refuses_an_unknown_field_by_name():
    refused("decision", good(note="x"), says="note")


@pytest.mark.parametrize("bad", ["2026-12-7", "20261207", "2026-12-07T00:00:00Z", "", 20261207, None,
                                 date(2026, 12, 7), "2026-13-01"])
def test_check_refuses_a_malformed_session(bad):
    refused("session", good(session=bad))


@pytest.mark.parametrize("day", [SATURDAY, "2026-12-06", HOLIDAY, "2027-01-01"])
def test_check_refuses_a_day_that_is_no_session(day):
    refused("session", good(session=day, written_at="2026-12-04T12:00:00Z"), says="not an XNYS session")


def test_check_refuses_a_session_before_the_forward_window():
    refused("session", good(session="2026-12-02", written_at="2026-12-01T12:00:00Z"), says="2026-12-03")
    refused("session", good(session="2025-06-02", written_at="2025-06-01T12:00:00Z"), says="2026-12-03")


def test_check_refuses_a_session_that_is_not_the_file_name():
    refused("session", good(), name="2026-12-08.json", says="2026-12-08.json")


@pytest.mark.parametrize("bad", ["2026-12-07 14:29:00Z", "2026-12-07T14:29:00", "2026-12-07T14:29:00+00:00",
                                 "2026-12-07T14:29Z", "2026-12-07T14:29:00.5Z", "2026-12-07T25:00:00Z",
                                 "2026-12-07", "", 1796653740, None])
def test_check_refuses_a_malformed_written_at(bad):
    refused("written_at", good(written_at=bad))


@pytest.mark.parametrize("late", [OPEN, "2026-12-07T14:30:01Z", "2026-12-07T21:00:00Z", "2026-12-08T09:00:00Z"])
def test_check_refuses_a_file_written_at_or_after_its_open(late):
    refused("written_at", good(written_at=late), says="open")


@pytest.mark.parametrize("bad", [None, [], "QQQ", 1, [["QQQ", 0.5]]])
def test_check_refuses_targets_that_are_not_an_object(bad):
    refused("targets", good(targets=bad))


@pytest.mark.parametrize("share", [0, 0.0, -0.1, -1, 1.01, 2, True, False, "0.5", None, float("nan"),
                                   float("inf"), [0.5]])
def test_check_refuses_a_bad_share_by_symbol(share):
    refused("targets", good(targets={"QQQ": share}), says="QQQ")


@pytest.mark.parametrize("share", [10 ** 400, -10 ** 400])
def test_check_refuses_a_share_too_big_for_a_float_and_does_not_raise_anything_else(share):   # A54
    refused("targets", good(targets={"QQQ": share}), says="QQQ")


def test_replay_of_a_decision_file_with_a_huge_share_is_a_refusal_not_a_crash(monkeypatch):    # A54
    monkeypatch.setattr(at, "session_open", lambda day: datetime(day.year, day.month, day.day, 14, 30, tzinfo=timezone.utc))
    dec = at.loads('{"session": "2026-12-07", "written_at": "' + BEFORE + '", "targets": {"SPY": 1' + "0" * 400
                   + '}, "reason": "x"}')
    r = at.Replay([dec], [date(2026, 12, 4), date(2026, 12, 7)])
    assert [s for s, _ in r.unused] == ["2026-12-07"]
    assert list(r.used) == []


def test_check_refuses_a_sum_above_one():
    refused("targets", good(targets={"QQQ": 0.6, "SPY": 0.5}), says="sum")
    refused("targets", good(targets={"QQQ": 1, "SPY": 0.001}), says="sum")


@pytest.mark.parametrize("sym", ["qqq", "Qqq", "BRK.B", "TOOLONG", "", "QQ1", " QQQ", "BTC/USD"])
def test_check_refuses_a_malformed_symbol(sym):
    refused("targets", good(targets={sym: 0.5}), says=repr(sym))


def block_zzzt(monkeypatch):
    """Make the made-up ZZZT a built-in blocked symbol (ALWAYS_BLOCKED is empty since ADR-0061)."""
    monkeypatch.setattr(at, "ALWAYS_BLOCKED", frozenset({"ZZZT"}))


def test_check_refuses_a_blocked_symbol_by_name_even_when_the_list_allows_it(monkeypatch):
    block_zzzt(monkeypatch)
    for symbols in (None, ALLOWED, ALLOWED | {"ZZZT"}):
        refused("targets", good(targets={"SPY": 0.5, "ZZZT": 0.1}), symbols=symbols, says="ZZZT")


def test_check_accepts_ant_like_any_other_symbol_adr_0061():
    at.check(good(targets={"SPY": 0.5, "ANT": 0.1}), symbols=ALLOWED | {"ANT"})


def test_check_refuses_a_symbol_that_is_no_candidate_by_name():
    refused("targets", good(targets={"SPY": 0.5, "TSLA": 0.1}), says="TSLA")
    at.check(good(targets={"SPY": 0.5, "TSLA": 0.1}))      # the shape alone is fine


@pytest.mark.parametrize("bad", ["", "   ", "two\nlines", "two\rlines", None, 3, ["x"]])
def test_check_refuses_a_malformed_reason(bad):
    refused("reason", good(reason=bad))


def test_allowed_symbols_is_spy_the_rule_and_the_candidates():
    rule = {"symbol": "QQQ", "strategy": "buyhold"}
    cands = [{"symbol": "IWM", "strategy": "buyhold"}, {"symbol": "QQQ", "strategy": "tsmom", "months": 12}]
    assert at.allowed_symbols(rule, cands) == {"SPY", "QQQ", "IWM"}
    assert at.allowed_symbols(None, []) == {"SPY"}
    assert "ANT" in at.allowed_symbols({"symbol": "ANT", "strategy": "buyhold"}, [])      # ADR-0061: not blocked


def test_allowed_symbols_leaves_out_a_blocked_one(monkeypatch):
    block_zzzt(monkeypatch)
    assert "ZZZT" not in at.allowed_symbols({"symbol": "ZZZT", "strategy": "buyhold"}, [])


def test_session_open_is_the_xnys_open_in_utc():
    assert at.session_open(date(2026, 12, 7)) == datetime(2026, 12, 7, 14, 30, tzinfo=timezone.utc)
    assert at.session_open(date(2027, 6, 1)) == datetime(2027, 6, 1, 13, 30, tzinfo=timezone.utc)   # summer time
    assert at.session_open(date(2026, 12, 24)) == datetime(2026, 12, 24, 14, 30, tzinfo=timezone.utc)  # early close
    for day in (date(2026, 12, 5), date(2026, 12, 25)):
        with pytest.raises(at.AITraderError):
            at.session_open(day)


# ---- reading a folder ---------------------------------------------------------------------------

def put(folder, decision, name=None):
    folder.mkdir(exist_ok=True)
    p = folder / (name or decision["session"] + ".json")
    p.write_text(json.dumps(decision), encoding="utf-8")
    return p


def test_load_dir_returns_every_file_oldest_first(tmp_path):
    f = tmp_path / "ai_trader"
    for day, at_ in (("2026-12-09", "2026-12-08T22:00:00Z"), (MON, BEFORE), ("2026-12-08", "2026-12-07T22:00:00Z")):
        put(f, good(session=day, written_at=at_))
    got = at.load_dir(f, ALLOWED)
    assert [d["session"] for d in got] == [MON, "2026-12-08", "2026-12-09"]
    assert got[0] == good()


def test_load_dir_of_an_empty_folder_is_an_empty_list(tmp_path):
    assert at.load_dir(tmp_path) == []


def test_load_dir_refuses_a_missing_folder(tmp_path):
    with pytest.raises(at.AITraderError) as e:
        at.load_dir(tmp_path / "nope")
    assert e.value.field == "dir"


def test_load_dir_names_the_file_and_the_field(tmp_path, monkeypatch):
    block_zzzt(monkeypatch)
    f = tmp_path / "ai_trader"
    put(f, good())
    put(f, good(session="2026-12-08", written_at="2026-12-07T22:00:00Z", targets={"ZZZT": 0.2}))
    with pytest.raises(at.AITraderError) as e:
        at.load_dir(f, ALLOWED)
    assert e.value.file == "2026-12-08.json" and e.value.field == "targets"
    assert str(e.value).startswith("2026-12-08.json: targets: ZZZT")


def test_load_dir_refuses_a_file_named_for_another_session(tmp_path):
    f = tmp_path / "ai_trader"
    put(f, good(), name="2026-12-08.json")
    with pytest.raises(at.AITraderError) as e:
        at.load_dir(f)
    assert (e.value.file, e.value.field) == ("2026-12-08.json", "session")


def test_load_dir_refuses_a_file_that_is_not_json_or_has_a_field_twice(tmp_path):
    f = tmp_path / "ai_trader"
    f.mkdir()
    (f / (MON + ".json")).write_text("{not json", encoding="utf-8")
    with pytest.raises(at.AITraderError) as e:
        at.load_dir(f)
    assert (e.value.file, e.value.field) == (MON + ".json", "file")
    twice = json.dumps(good())[:-1] + ', "reason": "another"}'
    (f / (MON + ".json")).write_text(twice, encoding="utf-8")
    with pytest.raises(at.AITraderError) as e:
        at.load_dir(f)
    assert (e.value.file, e.value.field) == (MON + ".json", "decision") and "reason" in str(e.value)


@pytest.mark.parametrize("name", ["notes.txt", "2026-12-7.json", "2026-12-07.json.bak", "latest.json"])
def test_load_dir_refuses_anything_else_in_the_folder(tmp_path, name):
    f = tmp_path / "ai_trader"
    put(f, good())
    (f / name).write_text("{}", encoding="utf-8")
    with pytest.raises(at.AITraderError) as e:
        at.load_dir(f)
    assert (e.value.file, e.value.field) == (name, "file")


def test_load_dir_refuses_a_folder_inside_the_folder(tmp_path):
    (tmp_path / "2026-12-08.json").mkdir()
    with pytest.raises(at.AITraderError) as e:
        at.load_dir(tmp_path)
    assert (e.value.file, e.value.field) == ("2026-12-08.json", "file")


# ---- the writer ---------------------------------------------------------------------------------

@pytest.fixture
def box(tmp_path):
    (tmp_path / "paper_rules.yaml").write_text(RULES, encoding="utf-8")
    (tmp_path / "candidates.yaml").write_text(CANDS, encoding="utf-8")
    return tmp_path


def run(box, session=MON, targets=TARGETS, reason="made up", now=BEFORE, rules="paper_rules.yaml",
        cands="candidates.yaml"):
    argv = ["--dir", str(box / "ai_trader"), "--session", session,
            "--targets", targets if isinstance(targets, str) else json.dumps(targets), "--reason", reason,
            "--rules", str(box / rules), "--candidates", str(box / cands)]
    if now is None:
        return ad.main(argv)
    clock = at.parse_instant(now, "now")                    # the clock is the script's own: tests patch it
    with mock.patch.object(ad, "_utcnow", lambda: clock):
        return ad.main(argv)


def written(box):
    f = box / "ai_trader"
    return sorted(p.name for p in f.iterdir()) if f.exists() else []


def assert_refused(box, capsys, field, says=None, **kw):
    assert run(box, **kw) == 2
    out = capsys.readouterr()
    assert out.out == "" and len(out.err.strip().splitlines()) == 1
    assert out.err.startswith(f"ai_decision: refused: {field}: ")
    if says:
        assert says in out.err
    assert written(box) == []


def test_one_minute_before_the_open_is_written(box, capsys):
    assert run(box) == 0
    assert written(box) == [MON + ".json"]
    d = json.loads((box / "ai_trader" / (MON + ".json")).read_text(encoding="utf-8"))
    assert d == {"session": MON, "written_at": BEFORE, "targets": TARGETS, "reason": "made up"}
    assert list(d) == ["session", "written_at", "targets", "reason"]
    assert at.load_dir(box / "ai_trader", ALLOWED) == [d]
    out = capsys.readouterr()
    assert out.err == "" and len(out.out.strip().splitlines()) == 1
    assert out.out.startswith("ai_decision: wrote ") and MON in out.out


def test_the_evening_before_and_all_cash_are_written(box):
    assert run(box, targets={}, now="2026-12-04T23:00:00Z") == 0       # Friday evening, for Monday
    d = at.load_dir(box / "ai_trader", ALLOWED)[0]
    assert d["targets"] == {} and d["written_at"] == "2026-12-04T23:00:00Z"


def test_written_at_is_the_clock_when_now_is_not_given(box, monkeypatch):
    monkeypatch.setattr(ad, "_utcnow", lambda: datetime(2026, 12, 7, 9, 0, 0, 987654, tzinfo=timezone.utc))
    assert run(box, now=None) == 0
    assert at.load_dir(box / "ai_trader")[0]["written_at"] == "2026-12-07T09:00:00Z"


@pytest.mark.parametrize("now", [OPEN, "2026-12-07T14:30:01Z", "2026-12-07T20:00:00Z", "2026-12-09T00:00:00Z"])
def test_at_the_open_and_after_it_are_refused(box, capsys, now):
    assert_refused(box, capsys, "session", says="open", now=now)


def test_the_real_clock_refuses_a_session_long_past(box, capsys):
    assert_refused(box, capsys, "session", says="open", session="2026-12-03", now=None)


@pytest.mark.parametrize("day", [SATURDAY, "2026-12-06", HOLIDAY])
def test_a_weekend_and_a_holiday_are_refused(box, capsys, day):
    assert_refused(box, capsys, "session", says="not an XNYS session", session=day, now="2026-12-04T12:00:00Z")


@pytest.mark.parametrize("day", ["2026-12-7", "07-12-2026", "tomorrow", "../2026-12-07", "2026-12-07.json"])
def test_a_malformed_session_is_refused(box, capsys, day):
    assert_refused(box, capsys, "session", session=day)
    assert list(box.rglob("*.json")) == []


def test_an_existing_file_is_exit_10_and_unchanged(box, capsys):
    assert run(box) == 0
    p = box / "ai_trader" / (MON + ".json")
    before = p.read_bytes()
    capsys.readouterr()
    assert run(box, targets={"SPY": 1}, reason="second thoughts", now="2026-12-07T14:29:30Z") == 10
    out = capsys.readouterr()
    assert out.out.startswith("ai_decision: already written") and out.err == ""
    assert p.read_bytes() == before and written(box) == [MON + ".json"]
    assert run(box, now="2026-12-07T15:00:00Z") == 10          # after the open too: still "already written"
    assert run(box, targets={"ZZZT": 0.5}) == 10
    assert p.read_bytes() == before


def test_an_existing_file_written_by_hand_is_not_overwritten(box):
    f = box / "ai_trader"
    f.mkdir()
    (f / (MON + ".json")).write_text("by hand", encoding="utf-8")
    assert run(box) == 10
    assert (f / (MON + ".json")).read_text(encoding="utf-8") == "by hand"


def test_a_share_of_zero_is_refused(box, capsys):
    assert_refused(box, capsys, "targets", says="QQQ", targets={"QQQ": 0, "SPY": 0.5})


def test_a_negative_share_is_refused(box, capsys):
    assert_refused(box, capsys, "targets", says="SPY", targets={"QQQ": 0.5, "SPY": -0.1})


def test_a_sum_above_one_is_refused(box, capsys):
    assert_refused(box, capsys, "targets", says="sum", targets={"QQQ": 0.6, "SPY": 0.5})


def test_a_blocked_symbol_is_refused_by_name(box, capsys, monkeypatch):
    block_zzzt(monkeypatch)
    assert_refused(box, capsys, "targets", says="ZZZT", targets={"SPY": 0.5, "ZZZT": 0.1})


def test_a_blocked_symbol_is_refused_even_as_the_rule_or_a_candidate(box, capsys, monkeypatch):
    block_zzzt(monkeypatch)
    (box / "z_rules.yaml").write_text(RULES.replace("QQQ", "ZZZT"), encoding="utf-8")
    (box / "z_cands.yaml").write_text("- {symbol: ZZZT, strategy: buyhold}\n", encoding="utf-8")
    assert_refused(box, capsys, "targets", says="ZZZT", targets={"ZZZT": 0.1}, rules="z_rules.yaml")
    assert_refused(box, capsys, "targets", says="ZZZT", targets={"ZZZT": 0.1}, cands="z_cands.yaml")


def test_a_symbol_that_is_no_candidate_is_refused_by_name(box, capsys):
    assert_refused(box, capsys, "targets", says="TSLA", targets={"SPY": 0.5, "TSLA": 0.1})


def test_spy_the_rule_and_a_candidate_are_all_allowed(box):
    assert run(box, targets={"SPY": 0.2, "QQQ": 0.2, "IWM": 0.2}) == 0


@pytest.mark.parametrize("targets", ["{not json", "[]", '"QQQ"', "0.5", '{"QQQ": "0.5"}', '{"QQQ": true}',
                                     '{"QQQ": NaN}', '{"QQQ": 0.2, "QQQ": 0.3}', '{"qqq": 0.5}', '{"QQQ": 1.5}',
                                     '{"QQQ": null}', ""])
def test_malformed_targets_are_refused(box, capsys, targets):
    assert_refused(box, capsys, "targets", targets=targets)


@pytest.mark.parametrize("reason", ["", "   ", "two\nlines"])
def test_a_malformed_reason_is_refused(box, capsys, reason):
    assert_refused(box, capsys, "reason", reason=reason)


@pytest.mark.parametrize("now", ["2026-12-07T09:00:00Z", "now", "", "2026-12-07"])
def test_now_is_an_unknown_flag_exit_2_through_the_parser_and_nothing_is_written(box, capsys, now):
    with pytest.raises(SystemExit) as e:
        ad.main(["--dir", str(box / "ai_trader"), "--session", MON, "--targets", "{}", "--reason", "x",
                 "--rules", str(box / "paper_rules.yaml"), "--candidates", str(box / "candidates.yaml"),
                 "--now", now])
    assert e.value.code == 2
    assert "--now" in capsys.readouterr().err
    assert written(box) == []


def test_a31_1_a_session_that_has_opened_is_refused_with_the_clock_set_after_its_open(box, capsys):
    # S6-A: session 2026-12-07 opened 14:30Z; the clock is 2026-12-08 12:00Z. Before, `--now 2026-12-07T09:00:00Z`
    # wrote it; there is no such flag now, so no call writes a decision stamped before the open.
    assert_refused(box, capsys, "session", says="open", now="2026-12-08T12:00:00Z")
    assert written(box) == []


def test_a31_1_a_session_not_yet_open_is_written_with_the_clock_before_its_open(box):
    assert run(box, now="2026-12-07T09:00:00Z") == 0
    assert at.load_dir(box / "ai_trader", ALLOWED)[0]["written_at"] == "2026-12-07T09:00:00Z"


def test_a31_1_the_script_text_has_no_now_flag():
    src = (ROOT / "scripts" / "ai_decision.py").read_text(encoding="utf-8")
    assert "--now" not in src


def test_a_bad_rules_or_candidates_file_is_refused(box, capsys):
    assert_refused(box, capsys, "rules", rules="nope.yaml")
    assert_refused(box, capsys, "candidates", cands="nope.yaml")
    (box / "bad.yaml").write_text("symbol: QQQ\nstrategy: martingale\nset_on: 2026-12-04\nreason: x\n",
                                  encoding="utf-8")
    assert_refused(box, capsys, "rules", rules="bad.yaml")
    (box / "badc.yaml").write_text("- {symbol: QQQ, strategy: martingale}\n", encoding="utf-8")
    assert_refused(box, capsys, "candidates", cands="badc.yaml")
    (box / "notalist.yaml").write_text("symbol: QQQ\n", encoding="utf-8")
    assert_refused(box, capsys, "candidates", cands="notalist.yaml")


def test_a_missing_flag_is_exit_2_with_nothing_written(box, capsys):
    with pytest.raises(SystemExit) as e:
        ad.main(["--dir", str(box / "ai_trader"), "--session", MON])
    assert e.value.code == 2 and written(box) == []


def test_there_is_no_flag_to_overwrite_or_to_set_written_at(box):
    for flag in ("--force", "--overwrite", "--written-at", "--now"):
        with pytest.raises(SystemExit) as e:
            ad.main(["--dir", str(box / "ai_trader"), "--session", MON, "--targets", "{}", "--reason", "x",
                     "--rules", str(box / "paper_rules.yaml"), "--candidates", str(box / "candidates.yaml"),
                     flag, "x"])
        assert e.value.code == 2
    assert written(box) == []


def test_the_code_names_no_broker_network_model_or_git():
    for p in (ROOT / "engine" / "ai_trader.py", ROOT / "scripts" / "ai_decision.py"):
        src = p.read_text(encoding="utf-8")
        for word in ("alpaca", "requests", "urllib", "socket", "subprocess", "anthropic", "http"):
            assert word not in src.lower(), f"{p.name} names {word}"


# ---- 24.4: --rules and --candidates go through the strict reader (A10) ------------------------------
@pytest.mark.parametrize("bad,word", [("months: 6\nmonths: 7\n", "months"), ("months: 010\n", "010")])
def test_a_rules_file_with_a_repeated_key_or_a_leading_zero_is_refused(box, capsys, bad, word):
    (box / "paper_rules.yaml").write_text(RULES + bad, encoding="utf-8")
    assert_refused(box, capsys, "rules", says=word)


@pytest.mark.parametrize("bad,word", [("months: 6, months: 7", "months"), ("months: 010", "010")])
def test_a_candidates_file_with_a_repeated_key_or_a_leading_zero_is_refused(box, capsys, bad, word):
    (box / "candidates.yaml").write_text("- {symbol: SPY, strategy: trend, " + bad + "}\n", encoding="utf-8")
    assert_refused(box, capsys, "candidates", says=word)


def test_20_5_a_crypto_pair_in_the_rules_file_is_refused_but_a_candidate_pair_is_allowed(box, capsys):
    (box / "pair.yaml").write_text(RULES.replace("QQQ", "BTC/USD"), encoding="utf-8")
    assert_refused(box, capsys, "rules", "simulate only", rules="pair.yaml")
    (box / "pc.yaml").write_text("- {symbol: BTC/USD, strategy: buyhold}\n", encoding="utf-8")
    assert "BTC/USD" in ad.load_symbols(box / "paper_rules.yaml", box / "pc.yaml")


# ---- 26.15: whole or not at all (A36), and only for the next session (A37) --------------------------
class _Crash(BaseException):
    """A process killed in the middle of a write (not an Exception, so nothing handles it)."""


def _crashing_open(monkeypatch, box):
    """Make every file the writer opens for writing under `box` take half its text and then die."""
    import builtins
    real_open = builtins.open

    class Half:
        def __init__(self, f):
            self.f = f

        def write(self, text):
            self.f.write(text[:len(text) // 2])
            self.f.flush()
            raise _Crash()

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.f.close()
            return False

        def __getattr__(self, name):
            return getattr(self.f, name)

    def fake(file, mode="r", *a, **kw):
        f = real_open(file, mode, *a, **kw)
        inside = str(box) in str(file) and "ai_trader" in str(file) or Path(str(file)).parent == box
        return Half(f) if inside and ("x" in mode or "w" in mode) else f

    monkeypatch.setattr(builtins, "open", fake)
    return lambda: monkeypatch.setattr(builtins, "open", real_open)


def test_a26_36_a_crash_in_the_middle_of_the_write_leaves_no_file_and_the_rerun_writes_it(box, monkeypatch, capsys):
    restore = _crashing_open(monkeypatch, box)
    with pytest.raises(_Crash):
        run(box)
    restore()
    assert written(box) == []                                    # nothing in ai_trader/, so load_dir sees nothing
    assert at.load_dir(box / "ai_trader") == []
    assert sorted(p.name for p in box.iterdir()) == ["ai_trader", "candidates.yaml", "paper_rules.yaml"]
    capsys.readouterr()
    assert run(box) == 0                                         # the rerun writes it
    assert at.load_dir(box / "ai_trader", ALLOWED) == [good()]
    assert run(box) == 10                                        # a second call writes nothing, exit 10
    assert written(box) == [MON + ".json"]


def test_a26_36_a_failed_link_leaves_neither_a_file_nor_a_temporary_file(box, monkeypatch):
    def refuse(src, dst, **kw):
        raise OSError("link refused")
    monkeypatch.setattr(ad.os, "link", refuse)
    assert run(box) == 2
    assert written(box) == []
    assert sorted(p.name for p in box.iterdir()) == ["ai_trader", "candidates.yaml", "paper_rules.yaml"]


def test_a26_36_two_writers_racing_for_one_session_write_one_file(box, monkeypatch):
    real_link = ad.os.link
    def other_writer_first(src, dst, **kw):                      # the other run links its file just before ours
        Path(dst).write_text("the other run", encoding="utf-8")
        return real_link(src, dst, **kw)
    monkeypatch.setattr(ad.os, "link", other_writer_first)
    assert run(box) == 10
    assert (box / "ai_trader" / (MON + ".json")).read_text(encoding="utf-8") == "the other run"
    assert sorted(p.name for p in box.iterdir()) == ["ai_trader", "candidates.yaml", "paper_rules.yaml"]


def test_a26_37_a_session_after_the_next_one_is_refused_naming_the_next(box, capsys):
    assert_refused(box, capsys, "session", says="2026-12-07", session="2026-12-08", now="2026-12-06T12:00:00Z")
    assert_refused(box, capsys, "session", says="next session", session="2026-12-21", now="2026-12-06T12:00:00Z")
    assert run(box, now="2026-12-06T12:00:00Z") == 0             # Sunday: Monday is the next session


def test_a26_37_the_next_session_skips_a_weekend_and_a_holiday(box, capsys):
    friday = "2026-12-04T23:00:00Z"
    assert_refused(box, capsys, "session", says="2026-12-07", session="2026-12-08", now=friday)
    eve = "2026-12-24T23:00:00Z"                                 # Christmas Day is no session: next is Monday 12-28
    assert_refused(box, capsys, "session", says="2026-12-28", session="2026-12-29", now=eve)
    assert run(box, session="2026-12-28", now=eve) == 0


def test_a26_37_after_the_open_the_session_after_is_the_next(box, capsys):
    assert_refused(box, capsys, "session", says="open", now="2026-12-07T15:00:00Z")      # Monday is open
    assert run(box, session="2026-12-08", now="2026-12-07T15:00:00Z") == 0                # Tuesday is next
    assert written(box) == ["2026-12-08.json"]
