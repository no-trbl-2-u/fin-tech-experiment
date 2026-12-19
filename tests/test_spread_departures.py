"""Spec 40, chunk 40.?osp-departures (A?crypto-departures, for the options pot): `spread_order.py departures add` appends
one record to the options pot's day departures file, the day's analytics carry the lines, the weekly review shows them and
the skill tells the session to run it. Fakes only: every dependency that could reach a broker, a key, the ledger or the
config raises if used."""
import io
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine.spreadtrade import departures as dep  # noqa: E402
import spread_order as cli  # noqa: E402

NOW = datetime(2026, 12, 18, 15, 45, 7, tzinfo=timezone.utc)      # 10:45:07 New York


def boom(*a, **k):
    raise AssertionError("a departures add must not use this")


@pytest.fixture
def env(tmp_path):
    ledger = tmp_path / "no" / "ledger.jsonl"
    deps = cli.Deps(now=lambda: NOW, market=boom, sessions=boom, leg_quotes=boom, open_interest=boom, daily_bars=boom,
                    make_broker=boom, sleep=boom, config_path=tmp_path / "missing.yaml",
                    limits_path=tmp_path / "missing-limits.yaml", stop_path=tmp_path / "STOP",
                    departures_dir=tmp_path / "dep")
    return deps, ledger, tmp_path


def run(env, *args):
    deps, ledger, _ = env
    out = io.StringIO()
    code = cli.main(["--ledger", str(ledger), "departures", "add", *args], env={}, out=out, deps=deps)
    return code, json.loads(out.getvalue().strip().splitlines()[-1])


GOOD = ("--step", "Finding underlyings and strikes", "--did", "took a wider short strike", "--why", "the 5-wide leg was crossed")


def test_a_departure_appends_one_line_of_exactly_four_fields(env):
    code, res = run(env, *GOOD)
    assert code == 0 and res["outcome"] == "recorded" and res["written"] is True and res["lines"] == 1
    f = env[2] / "dep" / "2026-12-18.jsonl"
    lines = f.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0]) == {"time": "2026-12-18T15:45:07Z", "step": GOOD[1],
                                    "did": GOOD[3], "why": GOOD[5]}
    run(env, *GOOD)
    assert len(f.read_text(encoding="utf-8").splitlines()) == 2        # appended, not replaced


@pytest.mark.parametrize("missing", ["--step", "--did", "--why"])
def test_a_missing_option_is_a_usage_error_and_writes_nothing(env, missing):
    args = list(GOOD)
    i = args.index(missing)
    del args[i:i + 2]
    code, res = run(env, *args)
    assert code == 2 and "error" in res
    assert not (env[2] / "dep").exists()


@pytest.mark.parametrize("field", ["--step", "--did", "--why"])
@pytest.mark.parametrize("blank", ["", "   ", "\n\t "])
def test_an_empty_field_is_refused_and_nothing_is_written(env, field, blank):
    args = list(GOOD)
    args[args.index(field) + 1] = blank
    code, res = run(env, *args)
    assert code == 1 and res["outcome"] == "invalid" and res["written"] is False
    assert field.lstrip("-") in res["reasons"][0]
    assert not (env[2] / "dep").exists()


def test_a_field_over_the_cap_is_refused(env):
    code, res = run(env, "--step", "x", "--did", "y" * (dep.MAX_CHARS + 1), "--why", "z")
    assert code == 1 and res["written"] is False and not (env[2] / "dep").exists()


def test_free_text_is_stored_as_given_and_cannot_break_the_one_line_per_record_rule(env):
    nasty = 'line one\nline two\r\n"quoted" \\ back\ttab   sep   \x1c \x85 café {"kind": "x"}'
    code, _ = run(env, "--step", nasty, "--did", nasty, "--why", nasty)
    assert code == 0
    raw = (env[2] / "dep" / "2026-12-18.jsonl").read_text(encoding="utf-8")
    assert raw.count("\n") == 1 and raw.endswith("\n")
    assert len(raw.splitlines()) == 1 and len(raw[:-1].split("\n")) == 1       # no separator splits it, str.splitlines included
    rec = json.loads(raw)
    assert rec["step"] == rec["did"] == rec["why"] == nasty                     # stored as given


def test_a_write_failure_is_a_json_error_exit_1_and_never_an_exception(env, tmp_path):
    deps, ledger, _ = env
    blocker = tmp_path / "blocker"
    blocker.write_text("a file, not a folder", encoding="utf-8")
    deps.departures_dir = blocker / "sub"
    code, res = run(env, *GOOD)
    assert code == 1 and res["error"] == "write_failed" and res["written"] is False


def test_it_touches_no_broker_ledger_config_or_key(env):
    code, _ = run(env, *GOOD)             # boom() fakes raise if used; the ledger and config paths do not exist
    assert code == 0
    assert not env[1].exists() and not env[1].parent.exists()


def test_the_departures_module_imports_no_broker_network_or_ledger():
    src = (ROOT / "engine" / "spreadtrade" / "departures.py").read_text(encoding="utf-8")
    for bad in ("alpaca", "requests", "urllib", "socket", "ledger", "broker", "os.environ"):
        assert not re.search(rf"^\s*(?:import|from)\s+\S*{bad}", src, re.M), bad


def test_the_default_folder_is_the_options_pots_own_and_the_module_names_no_other_track():
    assert dep.DEPARTURES_DIR == ROOT / "results" / "spreadtrade" / "departures"
    src = (ROOT / "engine" / "spreadtrade" / "departures.py").read_text(encoding="utf-8")
    assert "daytrade" not in src and "cryptotrade" not in src
    assert cli.Deps().departures_dir is None


def test_the_command_is_in_the_call_log_subcommands_and_the_gitignore_has_the_folder():
    src = (ROOT / "scripts" / "spread_order.py").read_text(encoding="utf-8")
    assert '"departures"' in src.split("@calllog.logged(")[1].split("\n")[0]
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "results/spreadtrade/departures/" in ignore


def test_the_file_is_named_for_the_new_york_date(env):
    late = datetime(2026, 12, 19, 2, 30, tzinfo=timezone.utc)          # 21:30 New York on the 18th
    env[0].now = lambda: late
    code, res = run(env, *GOOD)
    assert code == 0 and (env[2] / "dep" / "2026-12-18.jsonl").is_file() and not (env[2] / "dep" / "2026-12-19.jsonl").exists()


# ---- the day's analytics carry the lines under `departures` ---------------------------------------------------------------

import test_spread_analytics as ax  # noqa: E402   the analytics fixtures: a ledger written through the real Ledger
from test_spread_analytics import _clock, writer  # noqa: E402,F401   fixtures used by name

LINE_A = {"time": "2026-12-16T15:50:00Z", "step": "Finding underlyings and strikes", "did": "looked at an unlisted name", "why": "volume"}
LINE_B = {"time": "2026-12-16T16:05:00Z", "step": "Looking at the open units", "did": "closed early", "why": "line\nbreak   ok"}


def put_departures(tmp_path, lines, day="2026-12-16"):
    d = tmp_path / "res" / "departures"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{day}.jsonl").write_text("".join((x if isinstance(x, str) else json.dumps(x)) + "\n" for x in lines),
                                    encoding="utf-8")


def test_the_days_analytics_carry_the_departure_lines_in_file_order(writer, tmp_path):
    ax.multi_day(writer)
    put_departures(tmp_path, [LINE_A, LINE_B])
    code, res = ax.run(tmp_path, writer.path, "2026-12-16")
    assert code == 0 and res["departures"] == 2
    rec = ax.doc(tmp_path, "2026-12-16")
    assert rec["departures"] == [LINE_A, LINE_B] and all(m["field"] != "departures" for m in rec["missing"])


def test_no_departures_file_is_an_empty_list_and_no_missing_row(writer, tmp_path):
    ax.multi_day(writer)
    code, res = ax.run(tmp_path, writer.path, "2026-12-16")
    rec = ax.doc(tmp_path, "2026-12-16")
    assert code == 0 and res["departures"] == 0 and rec["departures"] == []
    assert all(m["field"] != "departures" for m in rec["missing"])


def test_a_bad_line_is_left_out_and_named_in_missing(writer, tmp_path):
    ax.multi_day(writer)
    put_departures(tmp_path, [LINE_A, "not json", json.dumps({**LINE_B, "why": ""}), json.dumps({**LINE_B, "extra": 1}), LINE_B])
    code, _ = ax.run(tmp_path, writer.path, "2026-12-16")
    rec = ax.doc(tmp_path, "2026-12-16")
    assert code == 0 and rec["departures"] == [LINE_A, LINE_B]
    assert [m["where"] for m in rec["missing"] if m["field"] == "departures"] == [
        "departures line 2", "departures line 3", "departures line 4"]


def test_departures_change_no_other_byte_of_the_days_analytics(writer, tmp_path):
    ax.multi_day(writer)
    ax.run(tmp_path, writer.path, "2026-12-16")
    without = ax.doc(tmp_path, "2026-12-16")
    put_departures(tmp_path, [LINE_A, LINE_B])
    ax.run(tmp_path, writer.path, "2026-12-16")
    with_ = ax.doc(tmp_path, "2026-12-16")
    without.pop("departures"), with_.pop("departures")
    assert without == with_


def test_a_departures_dir_option_reads_that_folder(writer, tmp_path):
    ax.multi_day(writer)
    other = tmp_path / "elsewhere"
    other.mkdir()
    (other / "2026-12-16.jsonl").write_text(json.dumps(LINE_A) + "\n", encoding="utf-8")
    code, _ = ax.run(tmp_path, writer.path, "2026-12-16", ("--departures-dir", str(other)))
    assert code == 0 and ax.doc(tmp_path, "2026-12-16")["departures"] == [LINE_A]


def test_the_analytics_script_still_opens_nothing_for_writing_but_its_own_file_and_names_the_option():
    src = (ROOT / "scripts" / "spread_analytics.py").read_text(encoding="utf-8")
    assert "--departures-dir" in src and "departures" in src


# ---- the weekly options reader shows the week's departures -------------------------------------------------------------------

import test_weekly_review as wk  # noqa: E402

DEP1 = {"time": "2026-12-08T14:50:00Z", "step": "Finding underlyings and strikes", "did": "looked at an unlisted name", "why": "volume"}
DEP2 = {"time": "2026-12-09T15:05:00Z", "step": "Looking at the open units", "did": "closed early", "why": "level"}


def _put(opts, **by_day):
    res = Path(opts[opts.index("--options-results-dir") + 1])
    for day, lines in by_day.items():
        p = res / "analytics" / f"2026-12-{day}.json"
        e = json.loads(p.read_text(encoding="utf-8"))
        e["departures"] = lines
        p.write_text(json.dumps(e), encoding="utf-8")


def test_the_week_shows_the_options_departures_count_and_text_in_day_order(tmp_path):
    opts = wk.opt_records(tmp_path)
    _put(opts, **{"09": [DEP2], "08": [DEP1, {**DEP1, "why": "second\nline"}, {**DEP1, "why": ""}, "text"]})
    d = wk.opt_ana(tmp_path, *opts)["departures"]
    assert d["count"] == 3 and d["unreadable"] == 2 and d["days"] == 2
    assert d["items"][0] == {"date": "2026-12-08", **DEP1} and d["items"][2] == {"date": "2026-12-09", **DEP2}
    assert d["why"] is None


def test_old_options_analytics_without_the_key_are_not_recorded_and_an_empty_list_is_zero(tmp_path):
    opts = wk.opt_records(tmp_path)
    d = wk.opt_ana(tmp_path, *opts)["departures"]
    assert d["count"] is None and d["items"] == [] and "no departures key" in d["why"]
    _put(opts, **{"08": [], "09": []})
    d = wk.opt_ana(tmp_path, *opts)["departures"]
    assert d["count"] == 0 and d["items"] == [] and d["why"] is None
