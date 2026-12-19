"""Plan 40.?osp-candidates: `spread_order.py candidates add` appends one checked record to the day's candidates file.
Fakes only: every dependency that could reach a broker, a key, the ledger or the config raises if it is used. No
network, no keys, nothing sent to Alpaca."""
import ast
import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import analytics_shapes as shapes  # noqa: E402
from engine.spreadtrade import candidates  # noqa: E402
import spread_order as cli  # noqa: E402

NOW = datetime(2026, 12, 18, 15, 5, tzinfo=timezone.utc)


def boom(*a, **k):
    raise AssertionError("a candidates add must not use this")


@pytest.fixture
def env(tmp_path):
    ledger = tmp_path / "no" / "ledger.jsonl"
    deps = cli.Deps(now=lambda: NOW, market=boom, sessions=boom, leg_quotes=boom, open_interest=boom, daily_bars=boom,
                    make_broker=boom, sleep=boom, config_path=tmp_path / "missing.yaml",
                    limits_path=tmp_path / "missing-limits.yaml", stop_path=tmp_path / "STOP",
                    candidates_dir=tmp_path / "cand")
    return deps, ledger, tmp_path


def run(env, *args, keys=None):
    deps, ledger, _ = env
    out = io.StringIO()
    code = cli.main(["--ledger", str(ledger), "candidates", "add", *args], env=keys if keys is not None else {},
                    out=out, deps=deps)
    return code, json.loads(out.getvalue().strip().splitlines()[-1])


def lines(env, day="2026-12-18"):
    f = env[2] / "cand" / f"{day}.jsonl"
    return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []


def test_valid_taken_candidate_is_appended_and_validates(env):
    code, res = run(env, "--symbol", "SPY", "--outcome", "taken", "--scan-rank", "1")
    assert code == 0 and res["outcome"] == "recorded" and res["written"] is True and res["lines"] == 1
    (line,) = lines(env)
    assert line["kind"] == "candidate"
    assert shapes.validate("candidate", line["record"]) == line["record"]
    assert line["record"] == {"symbol": "SPY", "seen_utc": "2026-12-18T15:05:00Z", "scan_rank": 1,
                              "outcome": "taken", "reason": None, "refusal_code": None}


@pytest.mark.parametrize("reason", ["no_setup", "spread", "cap", "time", "earnings_to_come", "halt"])
def test_each_allowed_skip_reason_is_accepted(env, reason):
    code, res = run(env, "--symbol", "QQQ", "--outcome", "skipped", "--reason", reason)
    assert code == 0 and res["written"] is True


def test_refused_carries_the_opens_code_and_lines_append(env):
    assert run(env, "--symbol", "IWM", "--outcome", "refused", "--refusal-code", "zero_qty")[0] == 0
    assert run(env, "--symbol", "AAPL", "--outcome", "skipped", "--reason", "spread")[0] == 0
    got = lines(env)
    assert [x["record"]["symbol"] for x in got] == ["IWM", "AAPL"]
    assert got[0]["record"]["refusal_code"] == "zero_qty"


def test_the_file_is_named_for_the_new_york_date(env):
    run(env, "--symbol", "SPY", "--outcome", "taken", "--seen-utc", "2026-12-19T03:30:00Z")   # 22:30 NY the day before
    assert len(lines(env, "2026-12-18")) == 1 and lines(env, "2026-12-19") == []


@pytest.mark.parametrize("reason", ["offering", "deal", "legal", "boring"])
def test_a_reason_outside_the_options_subset_is_refused(env, reason):
    code, res = run(env, "--symbol", "SPY", "--outcome", "skipped", "--reason", reason)
    assert code == 1 and res["outcome"] == "invalid" and res["written"] is False and res["reasons"]
    assert not (env[2] / "cand").exists()


def test_the_shared_reason_list_was_not_changed():
    assert set(candidates.ALLOWED_SKIP_REASONS) <= set(shapes.SKIP_REASONS)


@pytest.mark.parametrize("args", [
    ("--symbol", "AAA", "--outcome", "skipped"),
    ("--symbol", "AAA", "--outcome", "refused"),
    ("--symbol", "AAA", "--outcome", "taken", "--reason", "spread"),
    ("--symbol", "AAA", "--outcome", "skipped", "--reason", "spread", "--refusal-code", "x"),
    ("--symbol", "AAA", "--outcome", "maybe"),
    ("--symbol", "AAA", "--outcome", "taken", "--seen-utc", "yesterday"),
    ("--symbol", "AAA", "--outcome", "taken", "--seen-utc", "2026-13-45T25:61:00Z"),
])
def test_bad_record_is_refused_with_json_error_and_nothing_is_written(env, args):
    code, res = run(env, *args)
    assert code == 1 and res["outcome"] == "invalid" and res["written"] is False and res["reasons"]
    assert not (env[2] / "cand").exists()


def test_no_helper_options_exist(env):
    code, res = run(env, "--symbol", "AAA", "--outcome", "taken", "--helper-verdict", "go")
    assert code == 2 and "error" in res and not (env[2] / "cand").exists()


def test_a_field_outside_the_shape_is_refused():
    rec = {"symbol": "AAA", "seen_utc": "2026-12-18T14:45:00Z", "scan_rank": None, "outcome": "taken",
           "reason": None, "refusal_code": None, "price": 1.0}
    with pytest.raises(shapes.ShapeError):
        candidates.build(rec)


def test_touches_no_broker_clock_quote_key_ledger_or_config(env):
    deps, ledger, tmp = env
    keys = type("Keys", (dict,), {"__getitem__": boom, "get": boom, "__contains__": boom, "items": boom})()
    code, res = run(env, "--symbol", "SPY", "--outcome", "taken", keys=keys)
    assert code == 0 and res["written"] is True
    assert not ledger.exists() and not ledger.parent.exists()
    assert not (tmp / "STOP").exists()
    assert sorted(p.name for p in tmp.iterdir()) == ["cand"]


def test_a_failed_write_is_a_json_error_and_exit_1(env):
    (env[2] / "cand").write_text("a file where the folder should be")
    code, res = run(env, "--symbol", "SPY", "--outcome", "taken")
    assert code == 1 and res["error"] == "write_failed" and res["written"] is False


def test_the_other_subcommands_still_parse_as_before(env):
    p = cli._parser()
    a = p.parse_args(["open", "--decision", "x", "--dry"])
    assert (a.command, a.decision, a.dry) == ("open", "x", True)
    assert p.parse_args(["refresh"]).command == "refresh"
    assert p.parse_args(["status", "--mark"]).mark is True
    assert p.parse_args(["candidates", "add", "--symbol", "SPY", "--outcome", "taken"]).candidates_command == "add"
    deps, ledger, tmp = env
    out = io.StringIO()
    code = cli.main(["--ledger", str(ledger), "status"], env={}, out=out, deps=deps)
    assert code == 1 and "error" in json.loads(out.getvalue())          # unreadable config, as before


def test_call_log_names_the_subcommand_and_no_value(env):
    from engine.spreadtrade import calllog
    assert run(env, "--symbol", "SECRETSYM", "--outcome", "taken")[0] == 0
    (f,) = list(Path(calllog.CALLS_DIR).iterdir())
    text = f.read_text()
    rec = json.loads(text.splitlines()[-1])
    shapes.validate("call", rec)
    assert rec["command"] == "spread_order" and "candidates" in rec["args"] and "--symbol" in rec["args"]
    assert rec["outcome"] == "recorded" and "SECRETSYM" not in text


def test_the_handler_names_no_broker_ledger_config_key_or_limit():
    import inspect
    src = inspect.getsource(cli._candidates_add).split('"""')[2]
    for bad in ("make_broker", "Ledger", "ledger", "config", "limits", "env", "quote", "pot.", "governor", "sconfig"):
        assert bad not in src, bad


def test_the_module_names_no_broker_key_or_other_track():
    src = Path(candidates.__file__).read_text()
    tree = ast.parse(src)
    mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    mods |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert mods == {"json", "pathlib", "engine"}
    for other in ("daytrade", "cryptotrade", "crypto"):
        assert other not in src.lower()


def test_the_records_go_to_the_pots_own_results_folder_by_default():
    assert candidates.CANDIDATES_DIR == ROOT / "results" / "spreadtrade" / "candidates"
    assert cli.Deps().candidates_dir is None
