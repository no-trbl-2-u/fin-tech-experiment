"""Spec 40, chunk 40.?crypto-departures (A?crypto-departures): `crypto_order.py departures add` appends one record to
the crypto track's day departures file, the analytics carry the lines, the weekly review shows them and the skill tells
the session to run it. Fakes only: every dependency that could reach a broker, a key, the ledger or the config raises if used."""
import io
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine.cryptotrade import departures as dep  # noqa: E402
import crypto_order as cli  # noqa: E402

NOW = datetime(2026, 12, 11, 14, 45, 7, tzinfo=timezone.utc)


def boom(*a, **k):
    raise AssertionError("a departures add must not use this")


@pytest.fixture
def env(tmp_path):
    ledger = tmp_path / "no" / "ledger.jsonl"
    deps = cli.Deps(now=lambda: NOW, quote=boom, trade=boom, coins=boom, make_broker=boom, sleep=boom,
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
    src = (ROOT / "engine" / "cryptotrade" / "departures.py").read_text(encoding="utf-8")
    for bad in ("alpaca", "requests", "urllib", "socket", "ledger", "broker", "os.environ"):
        assert not re.search(rf"^\s*(?:import|from)\s+\S*{bad}", src, re.M), bad


def test_the_default_folder_is_the_crypto_tracks_own_and_the_module_names_no_stock_path():
    assert dep.DEPARTURES_DIR == ROOT / "results" / "cryptotrade" / "departures"
    src = (ROOT / "engine" / "cryptotrade" / "departures.py").read_text(encoding="utf-8")
    assert "daytrade" not in src
    assert cli.Deps().departures_dir is None


def test_the_command_is_in_the_call_log_subcommands_and_the_gitignore_has_the_folder():
    src = (ROOT / "scripts" / "crypto_order.py").read_text(encoding="utf-8")
    assert "departures" in src.split("@calllog.logged(")[1].split("\n")[0]
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "results/cryptotrade/departures/" in ignore


# ---- the day's analytics carry the lines under `departures` ---------------------------------------------------------------

import test_crypto_analytics as ax  # noqa: E402   the analytics fixtures: a world with a ledger and fake bars

LINE_A = {"time": "2026-12-11T14:50:00Z", "step": "Finding coins", "did": "looked at an unlisted coin", "why": "volume"}
LINE_B = {"time": "2026-12-11T15:05:00Z", "step": "The decision file", "did": "entered at 15:00", "why": "line\nbreak   ok"}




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
    deps = cli.Deps(now=lambda: datetime(2026, 12, 11, 14, 45, tzinfo=timezone.utc), departures_dir=w.out / "departures",
                    quote=boom, trade=boom, coins=boom, make_broker=boom, sleep=boom)
    out = io.StringIO()
    assert cli.main(["departures", "add", "--step", "s", "--did", "d\nd", "--why", "w"], env={}, out=out, deps=deps) == 0
    w.run()
    assert w.rec()["departures"] == [{"time": "2026-12-11T14:45:00Z", "step": "s", "did": "d\nd", "why": "w"}]



# ---- the weekly coin reader shows the week's departures ----------------------------------------------------------------------

import test_weekly_review as wk  # noqa: E402

DEP1 = {"time": "2026-12-08T14:50:00Z", "step": "Finding coins", "did": "looked at an unlisted coin", "why": "volume"}
DEP2 = {"time": "2026-12-09T15:05:00Z", "step": "The decision file", "did": "entered at 15:00", "why": "level"}


def _put(opts, **by_day):
    res = Path(opts[opts.index("--coin-results-dir") + 1])
    for day, lines in by_day.items():
        p = res / "analytics" / f"2026-12-{day}.json"
        env = json.loads(p.read_text(encoding="utf-8"))
        env["departures"] = lines
        p.write_text(json.dumps(env), encoding="utf-8")


def test_the_week_shows_the_crypto_departures_count_and_text_in_day_order(tmp_path):
    opts = wk.coin_records(tmp_path)
    _put(opts, **{"09": [DEP2], "08": [DEP1, {**DEP1, "why": "second\nline"}, {**DEP1, "why": ""}, "text"]})
    d = wk.coin_ana(tmp_path, *opts)["departures"]
    assert d["count"] == 3 and d["unreadable"] == 2 and d["days"] == 2
    assert d["items"][0] == {"date": "2026-12-08", **DEP1} and d["items"][2] == {"date": "2026-12-09", **DEP2}
    assert d["why"] is None


def test_old_crypto_analytics_without_the_key_are_not_recorded_and_an_empty_list_is_zero(tmp_path):
    opts = wk.coin_records(tmp_path)
    d = wk.coin_ana(tmp_path, *opts)["departures"]
    assert d["count"] is None and d["items"] == [] and "no departures key" in d["why"]
    _put(opts, **{"08": [], "09": []})
    d = wk.coin_ana(tmp_path, *opts)["departures"]
    assert d["count"] == 0 and d["items"] == [] and d["why"] is None
