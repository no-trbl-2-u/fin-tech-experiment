"""Spec 40, chunk 40.2 (A3): each stock day-trading script run adds one call-log line, and only names, never values.

No network, no keys, no broker: the scripts run with their `_run` replaced by a stub, or with a plain function under
the wrapper. Nothing is sent anywhere.
"""
import io
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import analytics_shapes as shapes  # noqa: E402
from engine.daytrade import calllog  # noqa: E402
import daytrade_data as data_cli  # noqa: E402

UTC = timezone.utc
T0 = datetime(2026, 12, 11, 15, 0, 0, tzinfo=UTC)
SECRET = "ZZ-distinct-value-91357"
ENV = {"APCA_API_KEY_ID": "k", "APCA_API_SECRET_KEY": "s"}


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


def run_data(argv, result=None, raises=None, buf=None):
    buf = buf if buf is not None else io.StringIO()

    def stub(a, ctx):
        if raises:
            raise raises
        return result

    orig = data_cli._run
    data_cli._run = stub
    try:
        code = data_cli.main(argv, env=dict(ENV), context_factory=lambda env, ua: object(), out=buf)
    finally:
        data_cli._run = orig
    return code, buf.getvalue()


# ---- A3 -----------------------------------------------------------------------------------------------------------

def test_a_run_adds_one_valid_line_with_times_exit_code_and_outcome(calls):
    code, out = run_data(["quote", "AAPL"], result={"outcome": "quoted", "fetched_at": "2026-12-11T14:59:58Z"})
    recs, files = lines(calls)
    assert code == 0 and files == ["2026-12-11.jsonl"] and len(recs) == 1
    r = recs[0]
    shapes.validate("call", r)
    assert r == {"command": "daytrade_data", "args": ["quote"], "start_utc": "2026-12-11T15:00:00Z",
                 "end_utc": "2026-12-11T15:00:02Z", "ms": 2500, "exit": 0, "outcome": "quoted",
                 "fetched_at": "2026-12-11T14:59:58Z"}
    assert json.loads(out)["outcome"] == "quoted"


def test_a_failing_run_is_logged_with_its_exit_code(calls):
    from engine.daytrade import data
    code, out = run_data(["quote", "AAPL"], raises=data.DataError("boom"))
    recs, _ = lines(calls)
    assert code == 1 and len(recs) == 1 and recs[0]["exit"] == 1 and recs[0]["outcome"] == "error"
    assert recs[0]["fetched_at"] is not None


def test_a_run_ended_by_argparse_exit_is_logged_and_still_raises(calls):
    @calllog.logged("daytrade_x", subcommands=("go",), clock=Clock(), calls_dir=calls)
    def main(argv=None, out=None):
        raise SystemExit(2)
    with pytest.raises(SystemExit) as e:
        main(["go"])
    recs, _ = lines(calls)
    assert e.value.code == 2 and recs[0]["exit"] == 2 and recs[0]["args"] == ["go"]


def test_an_uncaught_error_is_logged_and_still_raises(calls):
    @calllog.logged("daytrade_x", clock=Clock(), calls_dir=calls)
    def main(argv=None, out=None):
        raise RuntimeError("x")
    with pytest.raises(RuntimeError):
        main([])
    assert lines(calls)[0][0]["exit"] == 1


def test_the_time_source_and_folder_are_injectable(tmp_path):
    @calllog.logged("daytrade_x", clock=Clock(step=1), calls_dir=tmp_path / "c")
    def main(argv=None, out=None):
        return 0
    assert main([]) == 0
    assert lines(tmp_path / "c")[0][0]["ms"] == 1000


def test_the_default_folder_is_the_tracks_own_results_folder():
    import importlib
    src = Path(calllog.__file__).read_text()
    assert 'ROOT / "results" / "daytrade" / "calls"' in src
    assert Path(importlib.import_module("engine.daytrade.calllog").__file__).parent.name == "daytrade"


# ---- names only ---------------------------------------------------------------------------------------------------

def test_no_argument_value_reaches_the_log(calls):
    argv = ["--ledger", f"/tmp/{SECRET}/l.jsonl", f"--decision={SECRET}.json", "quote", SECRET, f"-{SECRET}",
            "--key", SECRET, "--top", "-5", "--Sym=" + SECRET, f"--{SECRET}"]
    run_data(argv, result={"outcome": "ok"})
    text = "".join(f.read_text() for f in calls.glob("*.jsonl"))
    assert SECRET not in text and "/tmp" not in text
    r = json.loads(text)
    assert r["args"] == ["--ledger", "--decision", "quote", "--key", "--top"]
    assert SECRET.lower() not in text.lower()


def test_arg_names_keeps_flags_and_known_subcommands_only():
    assert calllog.arg_names(["--ledger", "p", "buy", "--decision=f.json", "AAPL", "--dry", "-5", "-x"],
                             ("buy", "status")) == ["--ledger", "buy", "--decision", "--dry", "-x"]
    for name in calllog.arg_names(["--a-b", "--c=d", "pull"], ("pull",)):
        assert shapes.ARG_NAME.match(name)


# ---- a failed write changes nothing -------------------------------------------------------------------------------

def test_a_log_write_failure_leaves_exit_code_and_output_unchanged(tmp_path, monkeypatch):
    clean = tmp_path / "clean"
    monkeypatch.setattr(calllog, "CALLS_DIR", clean)
    code1, out1 = run_data(["quote", "AAPL"], result={"outcome": "quoted", "n": 1})
    assert lines(clean)[0]

    blocker = tmp_path / "blocked"
    blocker.write_text("a file where the folder should be")
    monkeypatch.setattr(calllog, "CALLS_DIR", blocker / "calls")
    code2, out2 = run_data(["quote", "AAPL"], result={"outcome": "quoted", "n": 1})
    assert (code2, out2) == (code1, out1)

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(calllog, "write_line", boom)
    code3, out3 = run_data(["quote", "AAPL"], result={"outcome": "quoted", "n": 1})
    assert (code3, out3) == (code1, out1)


def test_the_line_is_written_after_main_has_finished(tmp_path):
    seen = []

    @calllog.logged("daytrade_x", clock=Clock(), calls_dir=tmp_path / "c")
    def main(argv=None, out=None):
        seen.append(list((tmp_path / "c").glob("*")))      # nothing written before or during the run
        return 0
    main([])
    assert seen == [[]]


def test_a_non_json_last_line_gives_no_outcome(tmp_path):
    @calllog.logged("daytrade_x", clock=Clock(), calls_dir=tmp_path / "c")
    def main(argv=None, out=None):
        print("plain text", file=out or sys.stdout)
        return 0
    main([], out=io.StringIO())
    r = lines(tmp_path / "c")[0][0]
    assert r["outcome"] is None and r["fetched_at"] is None


# ---- every script is wrapped --------------------------------------------------------------------------------------

def test_every_day_trading_script_main_is_wrapped():
    scripts = sorted((ROOT / "scripts").glob("daytrade_*.py"))
    names = {p.stem for p in scripts}
    assert {"daytrade_data", "daytrade_flatten", "daytrade_ledger", "daytrade_order", "daytrade_report"} <= names
    import importlib
    for p in scripts:
        mod = importlib.import_module(p.stem)
        assert getattr(mod.main, "__calllog__", None) == p.stem, p.stem
        assert hasattr(mod.main, "__wrapped__")
