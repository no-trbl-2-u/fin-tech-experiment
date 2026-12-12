"""Spec 40, chunk 40.7 (A11, from A3): each crypto pot script run adds one call-log line, and only names, never values.

No network, no keys, no broker: the data script runs with fake data functions, the order script's `candidates add` is a
local file append, and a plain function runs under the wrapper. Nothing is sent anywhere.
"""
import io
import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import analytics_shapes as shapes  # noqa: E402
from engine.cryptotrade import calllog  # noqa: E402
import crypto_data as data_cli  # noqa: E402
import crypto_order as order_cli  # noqa: E402

UTC = timezone.utc
T0 = datetime(2026, 12, 11, 15, 0, 0, tzinfo=UTC)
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


def run_quote(argv, boom=False, buf=None):
    """crypto_data.main with fake market data; the script's own clock is fixed."""
    buf = buf if buf is not None else io.StringIO()
    q = {"bid": Decimal("99.5"), "ask": Decimal("100"), "bid_size": Decimal(1), "ask_size": Decimal(2),
         "time": T0 - timedelta(seconds=3)}
    t = {"price": Decimal("99.8"), "size": Decimal("0.5"), "time": T0 - timedelta(seconds=40)}

    def quote(symbol):
        if boom:
            raise ConnectionError("secret-looking text")
        return q
    deps = data_cli.Deps(now=lambda: T0, quote=quote, trade=lambda s: t)
    code = data_cli.main(argv, env={}, deps=deps, out=buf)
    return code, buf.getvalue()


# ---- the line -------------------------------------------------------------------------------------------------------

def test_a_run_adds_one_valid_line_with_times_exit_code_and_the_printed_stamp(calls):
    code, out = run_quote(["quote", "BTC/USD"])
    recs, files = lines(calls)
    assert code == 0 and files == ["2026-12-11.jsonl"] and len(recs) == 1
    r = recs[0]
    shapes.validate("call", r)
    assert r == {"command": "crypto_data", "args": ["quote"], "start_utc": "2026-12-11T15:00:00Z",
                 "end_utc": "2026-12-11T15:00:02Z", "ms": 2500, "exit": 0, "outcome": None,
                 "fetched_at": "2026-12-11T15:00:00Z"}
    assert json.loads(out)["symbol"] == "BTC/USD"


def test_a_failing_run_is_logged_with_its_exit_code_and_the_error_outcome(calls):
    code, _ = run_quote(["quote", "BTC/USD"], boom=True)
    recs, _ = lines(calls)
    assert code == 1 and len(recs) == 1 and recs[0]["exit"] == 1 and recs[0]["outcome"] == "error"


def test_a_run_ended_by_argparse_exit_is_logged_and_still_raises(calls):
    @calllog.logged("crypto_x", subcommands=("go",), clock=Clock(), calls_dir=calls)
    def main(argv=None, out=None):
        raise SystemExit(2)
    with pytest.raises(SystemExit) as e:
        main(["go"])
    recs, _ = lines(calls)
    assert e.value.code == 2 and recs[0]["exit"] == 2 and recs[0]["args"] == ["go"]


def test_an_uncaught_error_is_logged_and_still_raises(calls):
    @calllog.logged("crypto_x", clock=Clock(), calls_dir=calls)
    def main(argv=None, out=None):
        raise RuntimeError("x")
    with pytest.raises(RuntimeError):
        main([])
    assert lines(calls)[0][0]["exit"] == 1


def test_the_time_source_and_folder_are_injectable(tmp_path):
    @calllog.logged("crypto_x", clock=Clock(step=1), calls_dir=tmp_path / "c")
    def main(argv=None, out=None):
        return 0
    assert main([]) == 0
    assert lines(tmp_path / "c")[0][0]["ms"] == 1000


def test_the_default_folder_is_the_crypto_tracks_own_results_folder():
    src = Path(calllog.__file__).read_text()
    assert 'ROOT / "results" / "cryptotrade" / "calls"' in src
    assert Path(calllog.__file__).parent.name == "cryptotrade"
    assert "engine.daytrade" not in src and "daytrade" not in src.replace("day-trad", "")


def test_the_order_scripts_subcommands_are_named_and_the_candidates_add_outcome_is_read(calls, tmp_path):
    deps = order_cli.Deps(now=lambda: T0, candidates_dir=tmp_path / "cand")
    assert order_cli.main(["candidates", "add", "--symbol", "SECRET/USD", "--outcome", "taken"], env={},
                          out=io.StringIO(), deps=deps) == 0
    rec = lines(calls)[0][0]
    shapes.validate("call", rec)
    assert rec["command"] == "crypto_order" and rec["args"][0] == "candidates" and "--symbol" in rec["args"]
    assert rec["outcome"] == "recorded" and "SECRET" not in json.dumps(rec)


# ---- names only -------------------------------------------------------------------------------------------------------

def test_no_argument_value_reaches_the_log(calls):
    argv = ["--ledger", f"/tmp/{SECRET}/l.jsonl", f"--decision={SECRET}.json", "quote", SECRET, f"-{SECRET}",
            "--key", SECRET, "--top", "-5", "--Sym=" + SECRET, f"--{SECRET}", "--reason", f"sell {SECRET}"]
    run_quote(argv)
    text = "".join(f.read_text() for f in calls.glob("*.jsonl"))
    assert SECRET not in text and "/tmp" not in text and SECRET.lower() not in text.lower()
    r = json.loads(text)
    assert r["args"] == ["--ledger", "--decision", "quote", "--key", "--top", "--reason"]


def test_arg_names_keeps_flags_and_known_subcommands_only():
    assert calllog.arg_names(["--ledger", "p", "buy", "--decision=f.json", "BTC/USD", "--dry", "-5", "-x", "sell-target"],
                             ("buy", "status", "sell-target")) == ["--ledger", "buy", "--decision", "--dry", "-x",
                                                                   "sell-target"]
    for name in calllog.arg_names(["--a-b", "--c=d", "pull"], ("pull",)):
        assert shapes.ARG_NAME.match(name)


def test_no_price_key_or_account_data_is_in_a_line_of_the_log(calls):
    run_quote(["quote", "BTC/USD"])
    run_quote(["quote", "BTC/USD"], boom=True)
    rec = lines(calls)[0][0]
    assert set(rec) == set(shapes.CALL)                                  # exactly the shape: no price, no account field
    text = json.dumps(lines(calls)[0])
    for word in ("bid", "ask", "price", "equity", "cash", "account", "APCA", "secret"):
        assert word not in text.lower(), word


# ---- a failed write changes nothing -----------------------------------------------------------------------------------

def test_a_log_write_failure_leaves_exit_code_and_output_unchanged(tmp_path, monkeypatch):
    clean = tmp_path / "clean"
    monkeypatch.setattr(calllog, "CALLS_DIR", clean)
    code1, out1 = run_quote(["quote", "BTC/USD"])
    assert lines(clean)[0]

    blocker = tmp_path / "blocked"
    blocker.write_text("a file where the folder should be")
    monkeypatch.setattr(calllog, "CALLS_DIR", blocker / "calls")
    code2, out2 = run_quote(["quote", "BTC/USD"])
    assert (code2, out2) == (code1, out1)

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(calllog, "write_line", boom)
    code3, out3 = run_quote(["quote", "BTC/USD"])
    assert (code3, out3) == (code1, out1)


def test_a_failed_write_changes_nothing_for_a_refused_run_too(tmp_path, monkeypatch):
    monkeypatch.setattr(calllog, "CALLS_DIR", tmp_path / "ok")
    c1, o1 = run_quote(["quote", "BTC/USD"], boom=True)
    monkeypatch.setattr(calllog, "write_line", lambda *a, **k: (_ for _ in ()).throw(OSError("x")))
    c2, o2 = run_quote(["quote", "BTC/USD"], boom=True)
    assert (c1, o1) == (c2, o2) and c1 == 1


def test_the_line_is_written_after_main_has_finished(tmp_path):
    seen = []

    @calllog.logged("crypto_x", clock=Clock(), calls_dir=tmp_path / "c")
    def main(argv=None, out=None):
        seen.append(list((tmp_path / "c").glob("*")))      # nothing written before or during the run
        return 0
    main([])
    assert seen == [[]]


def test_a_non_json_last_line_gives_no_outcome(tmp_path):
    @calllog.logged("crypto_x", clock=Clock(), calls_dir=tmp_path / "c")
    def main(argv=None, out=None):
        print("plain text", file=out or sys.stdout)
        return 0
    main([], out=io.StringIO())
    r = lines(tmp_path / "c")[0][0]
    assert r["outcome"] is None and r["fetched_at"] is None


def test_a_script_without_an_out_parameter_is_still_logged_and_returns_its_code(tmp_path):
    @calllog.logged("crypto_x", clock=Clock(), calls_dir=tmp_path / "c")
    def main(argv=None):
        return 3
    assert main([]) == 3
    assert lines(tmp_path / "c")[0][0]["exit"] == 3


# ---- every script is wrapped --------------------------------------------------------------------------------------------

def test_every_crypto_pot_script_main_is_wrapped():
    import importlib
    scripts = sorted(p for p in (ROOT / "scripts").glob("crypto_*.py") if not p.stem.startswith("crypto_intraday_"))
    names = {p.stem for p in scripts}
    assert {"crypto_data", "crypto_flatten", "crypto_ledger", "crypto_order", "crypto_report",
            "crypto_analytics", "crypto_estimate", "crypto_shadow"} <= names
    for p in scripts:
        mod = importlib.import_module(p.stem)
        assert getattr(mod.main, "__calllog__", None) == p.stem, p.stem
        assert hasattr(mod.main, "__wrapped__")


def test_the_past_data_scripts_of_plan_36_are_not_this_tracks_and_are_left_alone():
    for p in (ROOT / "scripts").glob("crypto_intraday_*.py"):
        assert "calllog" not in p.read_text(encoding="utf-8"), p.name


def test_the_decorator_sits_directly_above_main_in_each_wrapped_script():
    for name in ("crypto_data", "crypto_flatten", "crypto_ledger", "crypto_report", "crypto_order", "crypto_estimate", "crypto_shadow"):
        src = (ROOT / "scripts" / f"{name}.py").read_text(encoding="utf-8").splitlines()
        i = next(n for n, line in enumerate(src) if line.startswith("def main("))
        assert src[i - 1].startswith("@") and "logged(" in src[i - 1], name
