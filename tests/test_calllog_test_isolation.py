"""The tests never write a track's real call log (plan 40.2, 40.7; plan/pending/calllog-test-leak.md).

Two ways a run got past the redirect in tests/conftest.py, each pinned here for both tracks:
  - a test that calls `monkeypatch.undo()` used to undo the redirect too (it shared the test's patcher);
  - a script run in a child process never saw a patched module attribute at all.

No network, no keys, no broker: the child processes run a script with `--help`, or import the call log and print.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

from engine.cryptotrade import calllog as crypto_calllog  # noqa: E402
from engine.daytrade import calllog as daytrade_calllog  # noqa: E402
from engine.spreadtrade import calllog as spread_calllog  # noqa: E402

TRACKS = [
    pytest.param(daytrade_calllog, "daytrade", "DAYTRADE_CALLS_DIR", "daytrade_analytics", id="daytrade"),
    pytest.param(crypto_calllog, "cryptotrade", "CRYPTOTRADE_CALLS_DIR", "crypto_analytics", id="cryptotrade"),
    pytest.param(spread_calllog, "spreadtrade", "SPREADTRADE_CALLS_DIR", "spread_order", id="spreadtrade"),
]


def real_folder(track):
    return ROOT / "results" / track / "calls"


def snapshot(folder):
    return {p.name: p.stat().st_size for p in folder.glob("*")} if folder.is_dir() else {}


def lines(folder):
    return [json.loads(x) for f in sorted(Path(folder).glob("*.jsonl")) for x in f.read_text().splitlines()]


def child(code, env):
    return subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True)


def show_folder(track):
    return f"from engine.{track} import calllog; print(calllog.CALLS_DIR)"


@pytest.mark.parametrize("calllog, track, env_name, command", TRACKS)
def test_every_test_starts_with_the_call_log_in_a_temp_folder(calllog, track, env_name, command):
    assert calllog.CALLS_DIR_ENV == env_name
    assert calllog.DEFAULT_CALLS_DIR == real_folder(track)
    assert Path(calllog.CALLS_DIR) != real_folder(track)
    assert ROOT not in Path(calllog.CALLS_DIR).resolve().parents
    assert os.environ[env_name] == str(calllog.CALLS_DIR)


@pytest.mark.parametrize("calllog, track, env_name, command", TRACKS)
def test_a_tests_own_undo_does_not_put_the_real_folder_back(calllog, track, env_name, command, monkeypatch):
    before, tmp = snapshot(real_folder(track)), Path(calllog.CALLS_DIR)
    monkeypatch.setattr(calllog, "_WORD", calllog._WORD)
    monkeypatch.undo()
    assert Path(calllog.CALLS_DIR) == tmp and os.environ[env_name] == str(tmp)

    @calllog.logged(command)
    def main(argv=None):
        return 0

    assert main([]) == 0
    assert [r["command"] for r in lines(tmp)] == [command]
    assert snapshot(real_folder(track)) == before


@pytest.mark.parametrize("calllog, track, env_name, command", TRACKS)
def test_a_script_run_in_a_child_process_logs_to_the_temp_folder_too(calllog, track, env_name, command):
    before, tmp = snapshot(real_folder(track)), Path(calllog.CALLS_DIR)
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / f"{command}.py"), "--help"], cwd=ROOT,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    (line,) = lines(tmp)
    assert (line["command"], line["args"], line["exit"]) == (command, ["--help"], 0)
    assert snapshot(real_folder(track)) == before


@pytest.mark.parametrize("calllog, track, env_name, command", TRACKS)
def test_a_child_process_reads_the_folder_from_the_environment(calllog, track, env_name, command, tmp_path):
    r = child(show_folder(track), dict(os.environ, **{env_name: str(tmp_path / "elsewhere")}))
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == str(tmp_path / "elsewhere")
    assert not (tmp_path / "elsewhere").exists()                  # importing the call log writes nothing


@pytest.mark.parametrize("value", [None, ""])
@pytest.mark.parametrize("calllog, track, env_name, command", TRACKS)
def test_without_the_variable_the_folder_is_the_tracks_own_as_before(calllog, track, env_name, command, value):
    env = {k: v for k, v in os.environ.items() if k != env_name}
    if value is not None:
        env[env_name] = value
    r = child(show_folder(track), env)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == str(real_folder(track))


@pytest.mark.parametrize("calllog, track, env_name, command", TRACKS)
def test_one_tracks_variable_does_not_move_the_other_tracks_folder(calllog, track, env_name, command, tmp_path):
    other = "cryptotrade" if track == "daytrade" else "daytrade"
    other_env = "CRYPTOTRADE_CALLS_DIR" if track == "daytrade" else "DAYTRADE_CALLS_DIR"
    env = {k: v for k, v in os.environ.items() if k != other_env}
    env[env_name] = str(tmp_path / "x")
    r = child(show_folder(other), env)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == str(real_folder(other))
