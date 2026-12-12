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
