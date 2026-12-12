"""Spec 35, chunk 35.22 (A?dt-departure-log; ADR-0062 item 6): `daytrade_order.py departures add` appends one record to
the day's departures file, the analytics carry the lines, the weekly review shows them and the skill tells the session
to run it. Fakes only: every dependency that could reach a broker, a key, the ledger or the config raises if used."""
import io
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine.daytrade import departures as dep  # noqa: E402
import daytrade_order as cli  # noqa: E402

NOW = datetime(2026, 12, 11, 14, 45, 7, tzinfo=timezone.utc)


def boom(*a, **k):
    raise AssertionError("a departures add must not use this")


@pytest.fixture
def env(tmp_path):
    ledger = tmp_path / "no" / "ledger.jsonl"
    deps = cli.Deps(now=lambda: NOW, clock=boom, quote=boom, make_broker=boom,
                    config_path=tmp_path / "missing.yaml", limits_path=tmp_path / "missing-limits.yaml",
                    stop_path=tmp_path / "STOP", departures_dir=tmp_path / "dep")
    return deps, ledger, tmp_path


def run(env, *args):
    deps, ledger, _ = env
    out = io.StringIO()
    code = cli.main(["--ledger", str(ledger), "departures", "add", *args], env={}, out=out, deps=deps)
    return code, json.loads(out.getvalue().strip().splitlines()[-1])


GOOD = ("--step", "5 Entry", "--did", "entered at the 09:40 bar", "--why", "gap held above the level")


def test_a_departure_appends_one_line_of_exactly_four_fields(env):
    code, res = run(env, *GOOD)
    assert code == 0 and res["outcome"] == "recorded" and res["written"] is True and res["lines"] == 1
    f = env[2] / "dep" / "2026-12-11.jsonl"
    lines = f.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0]) == {"time": "2026-12-11T14:45:07Z", "step": "5 Entry",
                                    "did": "entered at the 09:40 bar", "why": "gap held above the level"}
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
    raw = (env[2] / "dep" / "2026-12-11.jsonl").read_text(encoding="utf-8")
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
    src = (ROOT / "engine" / "daytrade" / "departures.py").read_text(encoding="utf-8")
    for bad in ("alpaca", "requests", "urllib", "socket", "ledger", "broker", "os.environ"):
        assert not re.search(rf"^\s*(?:import|from)\s+\S*{bad}", src, re.M), bad


# ---- the day's analytics carry the lines under `departures` ---------------------------------------------------------------

import test_daytrade_analytics as ax  # noqa: E402   the analytics fixtures: a world with a ledger and fake bars

LINE_A = {"time": "2026-12-10T14:50:00Z", "step": "6 Exit plan", "did": "stop at the range low", "why": "midpoint too tight"}
LINE_B = {"time": "2026-12-10T15:05:00Z", "step": "5 Entry", "did": "entered at 09:50", "why": "line\nbreak   ok"}


def put_departures(world, lines, day=ax.DAY):
    d = world.out / "departures"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{day}.jsonl").write_text("".join(
        (x if isinstance(x, str) else json.dumps(x)) + "\n" for x in lines), encoding="utf-8")


def test_the_days_analytics_carry_the_departure_lines_in_file_order(tmp_path):
    w = ax.World(tmp_path)
    put_departures(w, [LINE_A, LINE_B])
    code, res = w.run()
    assert code == 0 and res["departures"] == 2
    assert w.rec()["departures"] == [LINE_A, LINE_B]
    assert w.rec()["missing"] == [] or all(m["field"] != "departures" for m in w.rec()["missing"])


def test_no_departures_file_is_an_empty_list_and_no_missing_row(tmp_path):
    w = ax.World(tmp_path)
    code, res = w.run()
    assert code == 0 and res["departures"] == 0
    rec = w.rec()
    assert rec["departures"] == [] and all(m["field"] != "departures" for m in rec["missing"])


def test_a_bad_line_is_left_out_and_named_in_missing(tmp_path):
    w = ax.World(tmp_path)
    put_departures(w, [LINE_A, "not json", json.dumps({**LINE_B, "why": ""}), json.dumps({**LINE_B, "extra": 1}), LINE_B])
    code, _ = w.run()
    rec = w.rec()
    assert code == 0 and rec["departures"] == [LINE_A, LINE_B]
    assert [m["where"] for m in rec["missing"] if m["field"] == "departures"] == [
        "departures line 2", "departures line 3", "departures line 4"]


def test_departures_change_no_other_byte_of_the_days_analytics(tmp_path):
    (tmp_path / "a").mkdir(), (tmp_path / "b").mkdir()
    a, b = ax.World(tmp_path / "a"), ax.World(tmp_path / "b")
    put_departures(b, [LINE_A, LINE_B])
    a.run(), b.run()
    ra, rb = a.rec(), b.rec()
    ra.pop("departures"), rb.pop("departures")
    assert ra == rb


def test_a_departures_dir_option_reads_that_folder(tmp_path):
    w = ax.World(tmp_path)
    other = tmp_path / "elsewhere"
    other.mkdir()
    (other / f"{ax.DAY}.jsonl").write_text(json.dumps(LINE_A) + "\n", encoding="utf-8")
    code, _ = w.run("--departures-dir", str(other))
    assert code == 0 and w.rec()["departures"] == [LINE_A]


def test_the_record_the_command_writes_is_the_record_the_analytics_read(tmp_path):
    w = ax.World(tmp_path)
    deps = cli.Deps(now=lambda: datetime(2026, 12, 10, 14, 45, tzinfo=timezone.utc), departures_dir=w.out / "departures")
    out = io.StringIO()
    assert cli.main(["departures", "add", "--step", "s", "--did", "d\nd", "--why", "w"], env={}, out=out, deps=deps) == 0
    w.run()
    assert w.rec()["departures"] == [{"time": "2026-12-10T14:45:00Z", "step": "s", "did": "d\nd", "why": "w"}]


# ---- the skill tells the session to log every departure, and says logging is not permission -----------------------------------

import shlex  # noqa: E402
import test_daytrade_skill as sk  # noqa: E402

TITLE = "Departures from the skill (ADR-0062 item 6)"


def dep_section():
    return " ".join(sk.section(TITLE).split())


def test_the_skill_says_to_run_departures_add_at_the_moment_of_any_departure():
    c = dep_section()
    assert "at the moment of any departure" in c
    for kind in ("an entry", "a sizing", "an exit", "a timing", "a skipped or added step"):
        assert kind in c, kind
    assert "`departures add`" in c and "results/daytrade/departures/DATE.jsonl" in c
    assert "`--step`, `--did` and `--why`" in c and "refused when a field is empty" in c


def test_the_skill_says_logging_is_not_permission_and_the_hard_limits_may_not_be_departed_from():
    c = dep_section()
    assert "Logging a departure is not permission for it." in c
    assert "The hard limits may not be departed from, logged or not" in c
    for limit in ("the pot's limits", "the governor", "the entry window", "`flat_by`", "long only", "paper only",
                  "the ledger", "`config/limits.yaml`"):
        assert limit in c, limit


def test_departures_add_never_blocks_or_delays_an_order_and_sends_nothing():
    c = dep_section()
    assert "never holds an order up" in c and "never comes before a `buy`" in c
    assert "sends nothing, reads no key and does not touch the ledger, the pot or `buy`" in c
    assert "not a reason to stop" in c


def test_every_departures_command_in_the_skill_parses_with_the_three_options():
    seen = [(argv, line) for n, _p, argv, line in sk.commands() if n == "daytrade_order.py" and argv[0] == "departures"]
    assert seen
    for argv, line in seen:
        a = sk.PARSERS["daytrade_order.py"]().parse_args(argv)
        assert a.departures_command == "add" and a.step.strip() and a.did.strip() and a.why.strip(), line
        for text in (a.step, a.did, a.why):
            assert "\n" not in text


def test_the_departures_file_is_landed_with_the_days_files_and_the_hand_rule_is_unchanged():
    assert "`departures/DATE.jsonl`" in sk.FLAT and "the day's departures file when there is one" in sk.FLAT
    assert "Never cancel an order or sell a position by hand" in sk.FLAT       # another chunk changes this rule, not this one


def test_the_record_shape_is_pinned():
    assert dep.FIELDS == ("time", "step", "did", "why")
    rec = dep.build("2026-12-11T14:45:07Z", "5", "d", "w")
    assert set(rec) == set(dep.FIELDS) and dep.check_line(rec)
    assert not dep.check_line({**rec, "x": 1}) and not dep.check_line({k: rec[k] for k in ("time", "step", "did")})
    for bad in ({**rec, "time": "14:45"}, {**rec, "why": ""}, {**rec, "did": 3}):
        assert not dep.check_line(bad)
    with pytest.raises(dep.DepartureError):
        dep.build("2026-12-11T14:45:07Z", "5", "", "w")
