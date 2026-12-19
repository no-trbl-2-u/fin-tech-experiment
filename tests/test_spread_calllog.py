"""Plan 40.?osp-calls: each options pot script run adds one call-log line, and only names, never values.

No network, no keys, no broker: the order script runs with an unreadable config (a refusal that sends nothing), and plain
functions run under the wrapper. Nothing is sent anywhere."""
import ast
import io
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import analytics_shapes as shapes  # noqa: E402
from engine.spreadtrade import calllog  # noqa: E402
import spread_order as order_cli  # noqa: E402

UTC = timezone.utc
T0 = datetime(2026, 12, 18, 15, 0, 0, tzinfo=UTC)
SECRET = "ZZ-distinct-value-91357"


class Clock:
    def __init__(self, step=2.5):
        self.t, self.step = T0, step

    def __call__(self):
        t = self.t
        self.t = t + timedelta(seconds=self.step)
        return t


def lines(d):
    out = []
    for f in sorted(Path(d).glob("*.jsonl")):
        out += [json.loads(x) for x in f.read_text().splitlines()]
    return out, sorted(p.name for p in Path(d).glob("*.jsonl"))


@pytest.fixture
def calls(tmp_path, monkeypatch):
    d = tmp_path / "calls"
    monkeypatch.setattr(calllog, "CALLS_DIR", d)
    monkeypatch.setattr(calllog, "_utcnow", Clock())
    return d


def run_status(tmp_path, argv=("status",)):
    """spread_order.main with an unreadable config: a refusal that touches no network, key or broker."""
    buf = io.StringIO()
    deps = order_cli.Deps(now=lambda: T0, config_path=tmp_path / "missing.yaml", limits_path=tmp_path / "missing2.yaml",
                          stop_path=tmp_path / "STOP")
    code = order_cli.main(["--ledger", str(tmp_path / "nope" / "ledger.jsonl"), *argv], env={}, out=buf, deps=deps)
    return code, buf.getvalue()


# ---- the line -----------------------------------------------------------------------------------------------------

def test_a_run_adds_one_valid_line_named_for_the_script_and_subcommand(calls, tmp_path):
    code, out = run_status(tmp_path)
    recs, files = lines(calls)
    assert files == ["2026-12-18.jsonl"] and len(recs) == 1
    r = recs[0]
    shapes.validate("call", r)
    assert r["command"] == "spread_order" and r["args"] == ["--ledger", "status"] and r["exit"] == code
    assert r["start_utc"] == "2026-12-18T15:00:00Z" and r["end_utc"] == "2026-12-18T15:00:02Z" and r["ms"] == 2500
    assert not (tmp_path / "nope").exists()                      # the ledger was never made


def test_output_and_exit_code_are_those_of_the_unwrapped_main(calls, tmp_path):
    code, out = run_status(tmp_path)
    buf = io.StringIO()
    deps = order_cli.Deps(now=lambda: T0, config_path=tmp_path / "missing.yaml", limits_path=tmp_path / "missing2.yaml",
                          stop_path=tmp_path / "STOP")
    raw = order_cli.main.__wrapped__(["--ledger", str(tmp_path / "nope" / "ledger.jsonl"), "status"], env={}, out=buf,
                                     deps=deps)
    assert (raw, buf.getvalue()) == (code, out)


def test_a_usage_error_is_logged_with_exit_2(calls, tmp_path):
    code, out = run_status(tmp_path, ("open",))                  # --decision missing
    assert code == 2 and lines(calls)[0][0]["exit"] == 2


def test_a_run_ended_by_argparse_exit_is_logged_and_still_raises(calls):
    @calllog.logged("spread_x", subcommands=("go",), clock=Clock(), calls_dir=calls)
    def main(argv=None, out=None):
        raise SystemExit(2)
    with pytest.raises(SystemExit) as e:
        main(["go"])
    recs, _ = lines(calls)
    assert e.value.code == 2 and recs[0]["exit"] == 2 and recs[0]["args"] == ["go"]


def test_an_uncaught_error_is_logged_and_still_raises(calls):
    @calllog.logged("spread_x", clock=Clock(), calls_dir=calls)
    def main(argv=None, out=None):
        raise RuntimeError("x")
    with pytest.raises(RuntimeError):
        main([])
    assert lines(calls)[0][0]["exit"] == 1


def test_the_default_folder_is_the_pots_own_results_folder():
    src = Path(calllog.__file__).read_text()
    assert 'ROOT / "results" / "spreadtrade" / "calls"' in src
    assert calllog.CALLS_DIR_ENV == "SPREADTRADE_CALLS_DIR"
    assert calllog.DEFAULT_CALLS_DIR == ROOT / "results" / "spreadtrade" / "calls"
    for other in ("daytrade", "cryptotrade", "crypto", "stock"):
        assert other not in src.lower()


def test_the_pots_calllog_imports_nothing_of_another_track():
    tree = ast.parse(Path(calllog.__file__).read_text())
    mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    mods |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not [m for m in mods if "daytrade" in m or "cryptotrade" in m]


# ---- the guard writes its own day file ------------------------------------------------------------------------------

def test_a_subdir_run_writes_beside_not_into_the_trading_sessions_file(calls):
    @calllog.logged("spread_guard", clock=Clock(), subdir="guard")
    def guard(argv=None, out=None):
        return 0

    @calllog.logged("spread_order", clock=Clock())
    def order(argv=None, out=None):
        return 0
    guard([])
    order([])
    assert [r["command"] for r in lines(calls / "guard")[0]] == ["spread_guard"]
    assert [r["command"] for r in lines(calls)[0]] == ["spread_order"]


def test_the_guard_main_logs_to_the_guard_folder_and_follows_the_test_redirect(calls, tmp_path):
    import spread_guard
    assert spread_guard.main.__calllog__ == "spread_guard"
    buf = io.StringIO()
    spread_guard.main(["--ledger", str(tmp_path / "x" / "l.jsonl"), "--bogus"], out=buf, env={})
    recs, files = lines(calls / "guard")
    assert len(recs) == 1 and recs[0]["command"] == "spread_guard" and files == ["2026-12-18.jsonl"]


# ---- names only ---------------------------------------------------------------------------------------------------

def test_no_argument_value_reaches_the_log(calls, tmp_path):
    run_status(tmp_path, ("open", f"--decision={SECRET}.json", "--dry", f"-{SECRET}"))
    text = "".join(f.read_text() for f in calls.glob("*.jsonl"))
    assert SECRET not in text and SECRET.lower() not in text.lower()
    assert json.loads(text)["args"] == ["--ledger", "open", "--decision", "--dry"]


def test_arg_names_keeps_flags_and_known_subcommands_only():
    subs = ("status", "open", "close", "cancel", "refresh", "candidates", "hold")
    assert calllog.arg_names(["--ledger", "p", "open", "--decision=f.json", "SPY|2027-01-15|call|717|722", "--dry",
                              "-5", "hold"], subs) == ["--ledger", "open", "--decision", "--dry", "hold"]
    for name in calllog.arg_names(["--a-b", "--c=d", "pull"], ("pull",)):
        assert shapes.ARG_NAME.match(name)


# ---- a failed write changes nothing --------------------------------------------------------------------------------

def test_a_log_write_failure_leaves_exit_code_and_output_unchanged(tmp_path, monkeypatch):
    monkeypatch.setattr(calllog, "CALLS_DIR", tmp_path / "clean")
    code1, out1 = run_status(tmp_path)
    blocker = tmp_path / "blocked"
    blocker.write_text("a file where the folder should be")
    monkeypatch.setattr(calllog, "CALLS_DIR", blocker / "calls")
    assert run_status(tmp_path) == (code1, out1)

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(calllog, "write_line", boom)
    assert run_status(tmp_path) == (code1, out1)


def test_the_line_is_written_after_main_has_finished(tmp_path):
    seen = []

    @calllog.logged("spread_x", clock=Clock(), calls_dir=tmp_path / "c")
    def main(argv=None, out=None):
        seen.append(list((tmp_path / "c").glob("*")))
        return 0
    main([])
    assert seen == [[]]


# ---- every pot script is wrapped -----------------------------------------------------------------------------------

NOT_THIS_TRACKS = {"spread_cost_sample", "spread_model_check", "spread_test_run"}      # plan 44 past-data work


def test_every_pot_script_main_is_wrapped():
    import importlib
    scripts = sorted(p for p in (ROOT / "scripts").glob("spread_*.py") if p.stem not in NOT_THIS_TRACKS)
    names = {p.stem for p in scripts}
    assert {"spread_order", "spread_guard", "spread_ledger", "spread_report", "spread_whatif", "spread_analytics"} <= names
    for p in scripts:
        mod = importlib.import_module(p.stem)
        assert getattr(mod.main, "__calllog__", None) == p.stem, p.stem
        assert hasattr(mod.main, "__wrapped__")


def test_the_past_data_scripts_are_left_alone():
    for name in NOT_THIS_TRACKS:
        assert "calllog" not in (ROOT / "scripts" / f"{name}.py").read_text(encoding="utf-8"), name


def test_the_decorator_sits_directly_above_main_in_each_wrapped_script():
    for name in ("spread_order", "spread_guard", "spread_ledger", "spread_report", "spread_whatif", "spread_analytics"):
        src = (ROOT / "scripts" / f"{name}.py").read_text(encoding="utf-8").splitlines()
        i = next(n for n, line in enumerate(src) if line.startswith("def main("))
        assert src[i - 1].startswith("@") and "logged(" in src[i - 1], name


def test_the_order_scripts_wrapper_names_every_subcommand():
    sub = [a for a in order_cli._parser()._actions if a.dest == "command"][0]
    wrapped = ("status", "open", "close", "cancel", "refresh", "candidates", "hold", "departures")
    assert set(sub.choices) <= set(wrapped)
    src = (ROOT / "scripts" / "spread_order.py").read_text()
    assert '@calllog.logged("spread_order", subcommands=' + repr(wrapped).replace("'", '"') in src
