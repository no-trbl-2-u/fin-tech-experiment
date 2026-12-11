"""Spec 40, chunk 40.7 (A11, from A7): `crypto_order.py candidates add` appends one checked record to the day's candidates file.
Fakes only: every dependency that could reach a broker, a key, the ledger or the config raises if it is used. No
network, no keys, nothing sent to Alpaca."""
import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import analytics_shapes as shapes  # noqa: E402
import crypto_order as cli  # noqa: E402

NOW = datetime(2026, 12, 11, 14, 45, tzinfo=timezone.utc)


def boom(*a, **k):
    raise AssertionError("a candidates add must not use this")


@pytest.fixture
def env(tmp_path):
    """Deps whose every outside reach raises; a ledger path and config paths that must never be opened."""
    ledger = tmp_path / "no" / "ledger.jsonl"
    deps = cli.Deps(now=lambda: NOW, quote=boom, trade=boom, coins=boom, make_broker=boom, sleep=boom,
                    config_path=tmp_path / "missing.yaml", limits_path=tmp_path / "missing-limits.yaml",
                    stop_path=tmp_path / "STOP", candidates_dir=tmp_path / "cand")
    return deps, ledger, tmp_path


def run(env, *args, keys=None):
    deps, ledger, _ = env
    out = io.StringIO()
    code = cli.main(["--ledger", str(ledger), "candidates", "add", *args], env=keys if keys is not None else {},
                    out=out, deps=deps)
    return code, json.loads(out.getvalue().strip().splitlines()[-1])


def lines(env):
    f = env[2] / "cand" / "2026-12-11.jsonl"
    return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []


def test_valid_taken_candidate_is_appended_and_validates(env):
    code, res = run(env, "--symbol", "BTC/USD", "--outcome", "taken", "--scan-rank", "1")
    assert code == 0 and res["outcome"] == "recorded" and res["written"] is True and res["lines"] == 1
    (line,) = lines(env)
    assert line["kind"] == "candidate"
    assert shapes.validate("candidate", line["record"]) == line["record"]
    assert line["record"] == {"symbol": "BTC/USD", "seen_utc": "2026-12-11T14:45:00Z", "scan_rank": 1,
                              "outcome": "taken", "reason": None, "refusal_code": None}


def test_skipped_with_helper_answer_writes_two_checked_lines_and_appends(env):
    code, res = run(env, "--symbol", "ETH/USD", "--outcome", "skipped", "--reason", "deal", "--helper-verdict", "no_go",
                    "--helper-model", "small-model", "--helper-seconds", "41.5", "--helper-reread-agreed", "yes")
    assert code == 0 and res["lines"] == 2
    code, _ = run(env, "--symbol", "SOL/USD", "--outcome", "refused", "--refusal-code", "price_moved")
    assert code == 0
    got = lines(env)
    assert [x["kind"] for x in got] == ["candidate", "helper", "candidate"]
    assert got[1]["record"] == {"symbol": "ETH/USD", "verdict": "no_go", "model": "small-model", "seconds": 41.5,
                                "reread_agreed": True}
    for x in got:
        shapes.validate(x["kind"], x["record"])


@pytest.mark.parametrize("args", [
    ("--symbol", "AAA", "--outcome", "skipped", "--reason", "boring"),             # a reason outside the closed list
    ("--symbol", "AAA", "--outcome", "skipped"),                                   # skipped with no reason
    ("--symbol", "AAA", "--outcome", "refused"),                                   # refused with no code
    ("--symbol", "AAA", "--outcome", "taken", "--reason", "spread"),               # taken carries no reason
    ("--symbol", "AAA", "--outcome", "skipped", "--reason", "spread", "--refusal-code", "x"),
    ("--symbol", "AAA", "--outcome", "maybe"),
    ("--symbol", "AAA", "--outcome", "taken", "--seen-utc", "yesterday"),
    ("--symbol", "AAA", "--outcome", "taken", "--helper-verdict", "pass", "--helper-model", "m",
     "--helper-seconds", "3"),                                                     # not a helper verdict of the shape
    ("--symbol", "AAA", "--outcome", "taken", "--helper-verdict", "go"),           # helper answer incomplete
    ("--symbol", "AAA", "--outcome", "taken", "--helper-verdict", "go", "--helper-model", "m",
     "--helper-seconds", "nan"),
])
def test_bad_record_is_refused_with_json_error_and_nothing_is_written(env, args):
    code, res = run(env, *args)
    assert code == 1 and res["outcome"] == "invalid" and res["written"] is False and res["reasons"]
    assert not (env[2] / "cand").exists()


def test_the_bad_helper_stops_the_good_candidate_line_too(env):
    code, _ = run(env, "--symbol", "AAA", "--outcome", "taken", "--helper-verdict", "pass", "--helper-model", "m",
                  "--helper-seconds", "3")
    assert code == 1 and lines(env) == []


def test_a_field_outside_the_shape_is_refused(env):
    # the shape's own validator, which the subcommand calls for every line, refuses an extra field
    from engine.cryptotrade import candidates
    rec = {"symbol": "AAA", "seen_utc": "2026-12-11T14:45:00Z", "scan_rank": None, "outcome": "taken",
           "reason": None, "refusal_code": None, "price": 1.0}
    with pytest.raises(shapes.ShapeError):
        candidates.build(rec)
    code, res = run(env, "--symbol", "AAA", "--outcome", "taken", "--price", "1.0")     # no such option
    assert code == 2 and "error" in res and not (env[2] / "cand").exists()


def test_touches_no_broker_clock_quote_key_ledger_or_config(env):
    deps, ledger, tmp = env
    keys = type("Keys", (dict,), {"__getitem__": boom, "get": boom, "__contains__": boom, "items": boom})()
    code, res = run(env, "--symbol", "BTC/USD", "--outcome", "taken", keys=keys)      # every dep raises if used
    assert code == 0 and res["written"] is True
    assert not ledger.exists() and not ledger.parent.exists()                    # the ledger was never opened or made
    assert not (tmp / "STOP").exists()
    assert sorted(p.name for p in tmp.iterdir()) == ["cand"]


def test_a_failed_write_is_a_json_error_and_exit_1(env):
    deps, _, tmp = env
    (tmp / "cand").write_text("a file where the folder should be")
    code, res = run(env, "--symbol", "BTC/USD", "--outcome", "taken")
    assert code == 1 and res["error"] == "write_failed" and res["written"] is False


def test_buy_and_status_are_unchanged_by_the_new_subcommand(env):
    deps, ledger, tmp = env
    # `buy` still refuses a missing decision first, with the config read as before (here: unreadable, so a refusal)
    out = io.StringIO()
    code = cli.main(["--ledger", str(ledger), "buy", "--decision", str(tmp / "d.json")], env={}, out=out, deps=deps)
    res = json.loads(out.getvalue())
    assert code == 1 and res["outcome"] == "refused" and res["sent"] is False and res["codes"] == ["config_unreadable"]
    out = io.StringIO()
    code = cli.main(["--ledger", str(ledger), "status"], env={}, out=out, deps=deps)
    assert code == 1 and json.loads(out.getvalue())["error"] == "config_unreadable"
    parser = cli._parser()
    assert parser.parse_args(["buy", "--decision", "x", "--dry"]).dry is True
    assert parser.parse_args(["refresh"]).command == "refresh"


def test_call_log_names_the_subcommand_and_no_value(tmp_path):
    from engine.cryptotrade import calllog           # conftest points calllog.CALLS_DIR at a temp folder
    deps = cli.Deps(now=lambda: NOW, quote=boom, trade=boom, coins=boom, make_broker=boom, sleep=boom, candidates_dir=tmp_path / "cand")
    assert cli.main(["candidates", "add", "--symbol", "SECRETSYM/USD", "--outcome", "taken"], env={},
                    out=io.StringIO(), deps=deps) == 0
    files = list(Path(calllog.CALLS_DIR).iterdir())
    assert len(files) == 1
    text = files[0].read_text()
    rec = json.loads(text.splitlines()[-1])
    shapes.validate("call", rec)
    assert rec["args"][0] == "candidates" and "--symbol" in rec["args"] and rec["outcome"] == "recorded"
    assert "SECRETSYM/USD" not in text


def test_sell_target_refresh_and_the_other_paths_still_parse_as_before():
    p = cli._parser()
    a = p.parse_args(["sell-target", "--symbol", "BTC/USD", "--now", "--reason", "x"])
    assert (a.command, a.symbol, a.now, a.reason) == ("sell-target", "BTC/USD", True, "x")
    assert p.parse_args(["status"]).command == "status"
    assert p.parse_args(["candidates", "add", "--symbol", "BTC/USD", "--outcome", "taken"]).candidates_command == "add"


def test_the_handler_names_no_broker_ledger_config_key_or_limit():
    import inspect
    src = inspect.getsource(cli._candidates_add).split('"""')[2]           # the code, not its docstring
    for bad in ("make_broker", "Ledger", "ledger", "config", "limits", "env", "quote", "pot.", "governor", "coins"):
        assert bad not in src, bad
    assert cli.main.__calllog__ == "crypto_order"


def test_the_records_go_to_the_crypto_tracks_own_results_folder_by_default():
    from engine.cryptotrade import candidates
    assert candidates.CANDIDATES_DIR == ROOT / "results" / "cryptotrade" / "candidates"
    assert cli.Deps().candidates_dir is None
