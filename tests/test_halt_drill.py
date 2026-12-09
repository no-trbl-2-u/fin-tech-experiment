"""Halt drill (spec 13, plan/ARCHIVE.md, A4): a stop flag that is set, cannot be checked or has an
empty path lets no order through a full paper run.

Each drill runs scripts/daily_paper_run.py end to end through its entry point with made-up bars
and fake clients. Nothing is sent anywhere: no network, no broker. The flag and the ledger live
in pytest's temporary folder, never at config/STOP.

Not pinned here, because the owner has still to rule on it (docs/specs/stop-flag.md, differences
6 and 7): that a stopped run does no follow-up of earlier orders and writes no ledger record.
"""
import dataclasses
import os
import sys
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace as NS

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import daily_paper_run as cli  # noqa: E402

from engine import stop
from engine.alpaca_adapter import AlpacaPaperBroker
from engine.broker import Order, Rejection
from engine.ledger import Ledger
from engine.safety import Safety
from helpers import relaxed_limits
from synth import weekdays
from test_daily_paper_run import ENV, FakeTrading

UTC = timezone.utc


def clear_latch(ledger_path, kind):
    """The owner's clear (24.7): the file goes and a safety_latch_cleared note is appended."""
    Safety(Ledger(ledger_path), relaxed_limits()).clear(kind, "drill")
NOW = datetime(2024, 11, 21, 15, 0, tzinfo=UTC)          # a Thursday, market open, today's bar unknown


class MadeUpBars:
    """Stands in for the Alpaca data client: 300 made-up daily bars that end the day before NOW."""

    def __init__(self, last=date(2024, 11, 20), price=500.0):
        ds = [d for d in weekdays(date(2023, 6, 1), 400) if d <= last][-300:]
        self.bars = [NS(timestamp=datetime(d.year, d.month, d.day, 5, tzinfo=UTC), open=price, high=price + 1,
                        low=price - 1, close=price + i * 0.1, volume=1000) for i, d in enumerate(ds)]

    def get_stock_bars(self, req):
        return NS(data={"SPY": self.bars})


@pytest.fixture
def env(tmp_path):
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "exp").mkdir()
    (tmp_path / "exp" / "0001-x.md").write_text("- status: shakedown\n")
    (tmp_path / "flag").mkdir()                          # the flag gets a folder of its own
    return tmp_path


def flag_path(env):
    return env / "flag" / "STOP"


def go(env, stop_path, *extra, trading=None):
    argv = ["--experiment", "0001", "--limits", str(env / "limits.yaml"),
            "--experiments-dir", str(env / "exp"), "--ledger", str(env / "p" / "ledger.jsonl"),
            "--stop-path", str(stop_path), *extra]
    return cli.main(argv, data_client=MadeUpBars(), trading_client=trading or FakeTrading(),
                    request_builder=lambda *a: a, order_builder=lambda o: ("REQ", o.symbol, o.side, o.qty),
                    env=ENV, now=NOW)


def records(env):
    return list(Ledger(env / "p" / "ledger.jsonl"))


def assert_refused(env, stop_path, capsys):
    """A --submit run with this stop path ends REFUSED with exit code 2 and sends nothing."""
    t = FakeTrading()
    assert go(env, stop_path, "--submit", trading=t) == 2
    err = capsys.readouterr().err
    assert "REFUSED" in err and "STOP" in err
    assert t.submitted == []
    assert "order" not in [r["kind"] for r in records(env)]


def deny_lookups(monkeypatch, *paths):
    """Every lookup of these paths raises a permission error; other paths are looked up as usual."""
    denied = {os.path.normcase(os.fspath(p)) for p in paths}
    real_stat = os.stat

    def deny(p, *args, **kwargs):
        if not isinstance(p, int) and os.path.normcase(os.fspath(p)) in denied:
            raise PermissionError
        return real_stat(p, *args, **kwargs)
    monkeypatch.setattr(stop.os, "stat", deny)


# -- the drill is real: the same run sends its order when the flag is clear ---------------------
def test_clear_flag_lets_the_order_through(env):
    t = FakeTrading()
    assert go(env, flag_path(env), "--submit", trading=t) == 0
    assert len(t.submitted) == 1 and t.submitted[0][:3] == ("REQ", "SPY", "buy")


# -- the drill, each case with --submit ----------------------------------------------------------
def test_flag_set_before_the_run_sends_nothing(env, capsys):
    flag_path(env).write_text("")
    assert_refused(env, flag_path(env), capsys)


def test_flag_whose_parent_is_missing_sends_nothing(env, capsys):
    assert_refused(env, env / "nodir" / "STOP", capsys)


def test_flag_whose_parent_is_a_file_sends_nothing(env, capsys):
    (env / "afile").write_text("")
    assert_refused(env, env / "afile" / "STOP", capsys)


def test_flag_that_cannot_be_checked_sends_nothing(env, capsys, monkeypatch):
    # Same simulation as tests/test_alerts.py: the lookup fails, and the flag file is not there.
    assert not flag_path(env).exists()                   # checked first: pathlib's own lookup would be denied too
    deny_lookups(monkeypatch, flag_path(env), flag_path(env).parent)
    assert_refused(env, flag_path(env), capsys)


def test_directory_at_the_flag_path_sends_nothing(env, capsys):
    flag_path(env).mkdir()
    assert_refused(env, flag_path(env), capsys)


def test_empty_stop_path_sends_nothing(env, capsys, monkeypatch):
    monkeypatch.chdir(env)                               # "" must not fall back to the current directory
    assert_refused(env, "", capsys)


def test_flag_set_between_two_orders_stops_the_second(env, capsys, monkeypatch):
    # One strategy on one symbol gives one order, so the run's single order is split in two here.
    real = cli.weights_to_orders

    def two_orders(*args, **kwargs):
        (o,) = real(*args, **kwargs)
        half = round(o.qty / 2, 6)
        return [dataclasses.replace(o, qty=half), dataclasses.replace(o, qty=half)]
    monkeypatch.setattr(cli, "weights_to_orders", two_orders)

    class SetsFlagOnFirstOrder(FakeTrading):
        def submit_order(self, order_data):
            res = super().submit_order(order_data)
            flag_path(env).write_text("")                # the owner sets the flag while the run is going
            return res

    t = SetsFlagOnFirstOrder()
    assert go(env, flag_path(env), "--submit", trading=t) == 0
    assert len(t.submitted) == 1                         # the first order only
    out = capsys.readouterr().out
    assert "2 intended order(s)" in out and "rejected by stop" in out and "rejected 1" in out
    recs = records(env)
    assert [r["kind"] for r in recs].count("order") == 1
    refusal = recs[-1]
    assert refusal["kind"] == "refusal" and refusal["payload"]["source"] == "stop"
    assert Ledger(env / "p" / "ledger.jsonl").verify()[0]


# -- a dry run goes on and, as always, sends nothing ---------------------------------------------
@pytest.mark.parametrize("case", ["set", "parent missing", "directory", "empty"])
def test_dry_run_goes_on_and_sends_nothing(env, capsys, case):
    path = flag_path(env)
    if case == "set":
        path.write_text("")
    elif case == "parent missing":
        path = env / "nodir" / "STOP"
    elif case == "directory":
        path.mkdir()
    else:
        path = ""
    t = FakeTrading()
    assert go(env, path, trading=t) == 0
    assert "nothing sent" in capsys.readouterr().out and t.submitted == []


# -- the adapter by itself, given a stop path the run would never hand it ------------------------
@pytest.mark.parametrize("stop_path", ["", None])
def test_adapter_refuses_every_order_with_an_empty_or_missing_stop_path(tmp_path, monkeypatch, stop_path):
    monkeypatch.chdir(tmp_path)
    t = FakeTrading()
    led = Ledger(tmp_path / "ledger.jsonl")
    br = AlpacaPaperBroker(led, relaxed_limits(), 10_000, client=t, env=ENV,
                           request_builder=lambda o: "REQ", stop_path=stop_path)
    r = br.submit(Order("SPY", "buy", 1, est_price=100.0))
    assert isinstance(r, Rejection) and r.source == "stop"
    assert t.submitted == []
    assert list(led)[-1]["kind"] == "refusal" and list(led)[-1]["payload"]["source"] == "stop"


# -- engine.stop.is_stopped by itself ------------------------------------------------------------
def test_is_stopped_is_false_only_for_an_absent_flag_in_a_real_directory(tmp_path, monkeypatch):
    assert stop.is_stopped(tmp_path / "STOP") is False
    assert stop.is_stopped(str(tmp_path / "STOP")) is False
    monkeypatch.chdir(tmp_path)
    assert stop.is_stopped("STOP") is False              # bare name: the parent is the current directory


def test_is_stopped_when_something_is_at_the_path(tmp_path, monkeypatch):
    flag = tmp_path / "STOP"
    flag.write_text("")                                  # an empty file is enough
    assert stop.is_stopped(flag) is True
    monkeypatch.chdir(tmp_path)
    assert stop.is_stopped("STOP") is True
    flag.unlink()
    flag.mkdir()                                         # a directory counts as set
    assert stop.is_stopped(flag) is True


def test_is_stopped_when_the_parent_is_missing_or_a_file(tmp_path):
    (tmp_path / "afile").write_text("")
    assert stop.is_stopped(tmp_path / "nodir" / "STOP") is True
    assert stop.is_stopped(tmp_path / "afile" / "STOP") is True


@pytest.mark.parametrize("empty", ["", b""])
def test_is_stopped_empty_path_is_stopped(tmp_path, monkeypatch, empty):
    monkeypatch.chdir(tmp_path)                          # a real, empty current directory: no flag in it
    assert stop.is_stopped(empty) is True


@pytest.mark.parametrize("bad", [None, 0, 1.5, object(), ["STOP"], "bad\0name"])
def test_is_stopped_value_that_is_not_a_path_is_stopped(tmp_path, monkeypatch, bad):
    monkeypatch.chdir(tmp_path)
    assert stop.is_stopped(bad) is True


def test_is_stopped_permission_error_is_stopped(tmp_path, monkeypatch):
    def deny(p, *args, **kwargs):
        raise PermissionError
    monkeypatch.setattr(stop.os, "stat", deny)           # every lookup fails
    assert stop.is_stopped(tmp_path / "STOP") is True
    assert stop.is_stopped("STOP") is True


def test_is_stopped_permission_error_on_the_parent_only_is_stopped(tmp_path, monkeypatch):
    deny_lookups(monkeypatch, tmp_path)                  # the flag reads "not found", the parent cannot be read
    assert stop.is_stopped(tmp_path / "STOP") is True


def test_is_stopped_never_raises(tmp_path, monkeypatch):
    def boom(p, *args, **kwargs):
        raise RuntimeError("anything")
    monkeypatch.setattr(stop.os, "stat", boom)
    assert stop.is_stopped(tmp_path / "STOP") is True


# -- the permanent stop latches across runs (spec 13, plan/ARCHIVE.md, A1; ADR-0038) ---------------
def test_permanent_stop_latch_holds_across_runs_until_the_owner_clears_it(env, capsys):
    (env / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits(permanent_stop_usd=2000)))
    flag = flag_path(env)
    led = str(env / "p" / "ledger.jsonl")
    # Run 1: $2,500 below the deposits. The stop is hit, the buy is refused, the latch is written.
    t1 = FakeTrading(equity=7_500.0)
    assert go(env, flag, "--submit", "--deposited-usd", "10000", trading=t1) == 0
    assert t1.submitted == []
    assert "permanent stop" in capsys.readouterr().out
    assert os.path.exists(led + ".latch-permanent_stop")
    # Run 2, the next day: the account is back at the deposits, so the loss figure says 0. Still refused.
    t2 = FakeTrading(equity=10_000.0)
    cli_now = datetime(2024, 11, 22, 15, 0, tzinfo=UTC)
    argv = ["--experiment", "0001", "--limits", str(env / "limits.yaml"), "--experiments-dir", str(env / "exp"),
            "--ledger", led, "--stop-path", str(flag), "--submit", "--deposited-usd", "10000"]
    assert cli.main(argv, data_client=MadeUpBars(last=date(2024, 11, 21)), trading_client=t2,
                    request_builder=lambda *a: a, order_builder=lambda o: ("REQ", o.symbol, o.side, o.qty),
                    env=ENV, now=cli_now) == 0
    assert t2.submitted == []
    assert "latched" in capsys.readouterr().out
    # The owner deletes the latch file: the next run sends its order.
    clear_latch(led, "permanent_stop")
    t3 = FakeTrading(equity=10_000.0)
    assert cli.main(argv, data_client=MadeUpBars(last=date(2024, 11, 21)), trading_client=t3,
                    request_builder=lambda *a: a, order_builder=lambda o: ("REQ", o.symbol, o.side, o.qty),
                    env=ENV, now=cli_now) == 0
    assert len(t3.submitted) == 1


def _next_day_run(env, led, flag, trading, now):
    argv = ["--experiment", "0001", "--limits", str(env / "limits.yaml"), "--experiments-dir", str(env / "exp"),
            "--ledger", led, "--stop-path", str(flag), "--submit", "--deposited-usd", "10000"]
    return cli.main(argv, data_client=MadeUpBars(last=(now.date() - timedelta(days=1))),
                    trading_client=trading, request_builder=lambda *a: a,
                    order_builder=lambda o: ("REQ", o.symbol, o.side, o.qty), env=ENV, now=now)


# -- de-risk in the daily run: 15% below the peak the target is cut to 50% (A6, ADR-0038) --------
def test_derisk_halves_the_order_until_equity_is_back_within_ten_percent(env, capsys):
    led, flag = str(env / "p" / "ledger.jsonl"), flag_path(env)
    days = [datetime(2024, 11, d, 15, 0, tzinfo=UTC) for d in (21, 22, 25, 26)]
    qty = {}
    for day, equity in zip(days, (10_000.0, 8_500.0, 8_800.0, 9_000.0)):     # peak, 15% below, 12% below, 10% below
        t = FakeTrading(equity=equity)
        assert _next_day_run(env, led, flag, t, day) == 0
        (req,) = t.submitted
        qty[equity] = req[3]
    out = capsys.readouterr().out
    assert qty[8_500.0] == pytest.approx(qty[10_000.0] * 0.5, rel=0.02)
    assert qty[8_800.0] == pytest.approx(qty[10_000.0] * 0.5, rel=0.02)      # stays cut
    assert qty[9_000.0] == pytest.approx(qty[10_000.0], rel=0.02)            # back to the full target
    assert out.count("de-risk (ADR-0038)") == 2


# -- the drawdown halt in the daily run: 22% below the peak, no buy until the owner clears it (A7) --
def test_drawdown_halt_blocks_buys_across_runs_until_the_owner_clears_it(env, capsys):
    led, flag = str(env / "p" / "ledger.jsonl"), flag_path(env)
    days = [datetime(2024, 11, d, 15, 0, tzinfo=UTC) for d in (21, 22, 25, 26)]
    t1 = FakeTrading(equity=10_000.0)
    assert _next_day_run(env, led, flag, t1, days[0]) == 0 and len(t1.submitted) == 1       # sets the peak
    t2 = FakeTrading(equity=7_800.0)                                                        # 22% below it
    assert _next_day_run(env, led, flag, t2, days[1]) == 0
    assert t2.submitted == [] and "drawdown halt" in capsys.readouterr().out
    assert os.path.exists(led + ".latch-halt")
    t3 = FakeTrading(equity=10_000.0)                                                       # recovered, still halted
    assert _next_day_run(env, led, flag, t3, days[2]) == 0
    assert t3.submitted == [] and "halt" in capsys.readouterr().out
    clear_latch(led, "halt")                                                                # the owner clears it
    t4 = FakeTrading(equity=10_000.0)
    assert _next_day_run(env, led, flag, t4, days[3]) == 0 and len(t4.submitted) == 1


def test_a_halt_still_blocks_buys_on_a_fresh_runner_with_only_the_pushed_ledger(env, capsys):
    led, flag = str(env / "p" / "ledger.jsonl"), flag_path(env)
    days = [datetime(2024, 11, d, 15, 0, tzinfo=UTC) for d in (21, 22, 25)]
    assert _next_day_run(env, led, flag, FakeTrading(equity=10_000.0), days[0]) == 0
    t2 = FakeTrading(equity=7_800.0)
    assert _next_day_run(env, led, flag, t2, days[1]) == 0 and t2.submitted == []
    assert os.path.exists(led + ".latch-halt")
    os.remove(led + ".latch-halt")                          # the paper-run branch carries the ledger and nothing else
    t3 = FakeTrading(equity=10_000.0)
    assert _next_day_run(env, led, flag, t3, days[2]) == 0
    assert t3.submitted == [] and "halt" in capsys.readouterr().out


def test_a_permanent_stop_still_blocks_buys_on_a_fresh_runner(env, capsys):
    (env / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits(permanent_stop_usd=2000)))
    led, flag = str(env / "p" / "ledger.jsonl"), flag_path(env)
    t1 = FakeTrading(equity=7_500.0)
    assert go(env, flag, "--submit", "--deposited-usd", "10000", trading=t1) == 0 and t1.submitted == []
    os.remove(led + ".latch-permanent_stop")
    t2 = FakeTrading(equity=10_000.0)
    assert _next_day_run(env, led, flag, t2, datetime(2024, 11, 22, 15, 0, tzinfo=UTC)) == 0
    assert t2.submitted == [] and "latched" in capsys.readouterr().out
